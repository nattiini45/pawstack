// Pawstack native Amp plugin: registers the compiled skills, injects the always-on rules and
// routes Amp's plugin events through the Python hook engine (hooks/shims/amp.py).
import type { PluginAPI, ToolCall, ToolResultEvent, ToolResultResult } from '@ampcode/plugin'
import { spawn } from 'node:child_process'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { homedir } from 'node:os'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

export const description = 'Pawstack: failure-driven working rules, on-demand playbooks, and safety guards for Amp.'

const pluginRoot = fileURLToPath(new URL('.', import.meta.url))
const shim = join(pluginRoot, 'hooks', 'shims', 'amp.py')
const gate = join(pluginRoot, 'hooks', 'shims', 'cli_gate.py')

interface HookReply {
	context?: string
	decision?: 'allow' | 'warn' | 'ask' | 'deny'
	message?: string
	note?: string
	continue?: string
	error?: string
}

function run(command: string, args: string[], stdin: string, timeoutMs: number): Promise<{ code: number | null; stdout: string }> {
	return new Promise((done, fail) => {
		const child = spawn(command, args, {
			cwd: pluginRoot,
			env: { ...process.env, PYTHONUTF8: '1' },
			stdio: ['pipe', 'pipe', 'ignore'],
			windowsHide: true,
		})
		let stdout = ''
		const timer = setTimeout(() => {
			child.kill('SIGKILL')
			fail(new Error(`timed out after ${timeoutMs} ms`))
		}, timeoutMs)
		child.stdout.setEncoding('utf8')
		child.stdout.on('data', (chunk: string) => (stdout += chunk))
		child.stdin.on('error', () => {}) // The child may exit before it reads everything; its exit is handled below.
		child.on('error', (error) => {
			clearTimeout(timer)
			fail(error)
		})
		child.on('close', (code) => {
			clearTimeout(timer)
			done({ code, stdout })
		})
		child.stdin.end(stdin)
	})
}

async function findPython(): Promise<string> {
	for (const candidate of [process.env.PAWSTACK_PYTHON, 'python3', 'python']) {
		if (!candidate) continue
		const probe = await run(candidate, ['-c', 'import sys; sys.exit(sys.version_info < (3, 10))'], '', 5_000).catch(() => null)
		if (probe?.code === 0) return candidate
	}
	throw new Error('Python 3.10+ was not found on PATH (set PAWSTACK_PYTHON)')
}

function annotate(event: ToolResultEvent, note: string): ToolResultResult {
	const output = event.output as any
	if (event.status !== 'done') return { status: event.status, error: `${event.error ?? ''}\n${note}`, output }
	if (typeof output === 'string') return { status: 'done', output: `${output}\n\n${note}` }
	if (Array.isArray(output)) return { status: 'done', output: [...output, { type: 'text', text: note }] }
	for (const key of ['output', 'diff']) {
		if (typeof output?.[key] === 'string') return { status: 'done', output: { ...output, [key]: `${output[key]}\n${note}` } }
	}
	if (Array.isArray(output?.content)) {
		return { status: 'done', output: { ...output, content: [...output.content, { type: 'text', text: note }] } }
	}
	return undefined
}

/** True when this turn armed something that wakes the thread later, so a promise to check back is honest. */
function armsWake(name: string, input: Record<string, unknown>): boolean {
	if (name === 'Task') return input.mode === 'async'
	if (name === 'code_exec') return /\b(set_schedule|update_schedule|create_\w+_subscription)\b/.test(String(input.code))
	return name === 'create_thread' || name === 'send_thread_message'
}

export default async function (amp: PluginAPI) {
	const root = amp.system.workspaceRoot ? amp.helpers.filePathFromURI(amp.system.workspaceRoot) : homedir()
	const notes = new Map<string, string>() // Warnings from tool.call, shown with that call's result.
	const warned = new Set<string>() // Threads already told that guards are down.
	const injectedWithoutPython = new Set<string>()
	let python: Promise<string> | undefined

	// A failed lookup is retried on the next call, so one slow probe does not leave the guards off.
	const getPython = () =>
		(python ??= findPython().catch((error) => {
			python = undefined
			throw error
		}))

	const hook = async (event: string, payload: Record<string, unknown>, timeoutMs: number): Promise<HookReply> => {
		try {
			const { stdout } = await run(await getPython(), ['-B', shim, event], JSON.stringify({ root, cwd: root, ...payload }), timeoutMs)
			return JSON.parse(stdout) as HookReply
		} catch (error) {
			return { error: error instanceof Error ? error.message : String(error) }
		}
	}

	const guardsDown = async (threadID: string, reason: string, notify: (message: string) => Promise<void>): Promise<string> => {
		const message = `[pawstack] Safety guards did NOT run: ${reason}. Treat /careful, /freeze and git rules as advisory and tell the user.`
		amp.logger.log(message)
		if (!warned.has(threadID)) {
			warned.add(threadID)
			await notify(message).catch(() => {})
		}
		return message
	}

	const describe = (event: ToolCall) => {
		const shell = amp.helpers.shellCommandFromToolCall(event)
		return {
			tool: event.tool,
			input: event.input,
			command: shell?.command,
			cwd: resolve(root, shell?.dir ?? '.'),
			files: amp.helpers.filesModifiedByToolCall(event)?.map((uri) => amp.helpers.filePathFromURI(uri)) ?? [],
		}
	}
	const guarded = (call: ReturnType<typeof describe>) =>
		Boolean(call.command) ||
		call.files.length > 0 ||
		['create_file', 'edit_file', 'apply_patch', 'Read'].includes(call.tool) ||
		call.tool.startsWith('mcp__')

	const skillsDir = join(pluginRoot, 'skills')
	for (const name of existsSync(skillsDir) ? readdirSync(skillsDir).sort() : []) {
		if (existsSync(join(skillsDir, name, 'SKILL.md'))) await amp.registerSkill({ path: `skills/${name}` })
	}

	amp.on('agent.start', async (event, ctx) => {
		// Amp has no compaction event, but compaction changes the first message the model sees.
		const visible = await ctx.thread.messages({ from: 'start', limit: 1 }).catch(() => [])
		const reply = await hook(
			'UserPromptSubmit',
			{ session_id: event.thread.id, prompt: event.message, context_id: String(visible[0]?.id ?? '') },
			15_000,
		)
		if (!reply.error) return reply.context ? { message: { content: reply.context } } : {}

		const warning = await guardsDown(event.thread.id, reply.error, (message) => ctx.ui.notify(message))
		if (injectedWithoutPython.has(event.thread.id)) return {}
		injectedWithoutPython.add(event.thread.id)
		const rules = readFileSync(join(pluginRoot, 'rules.md'), 'utf8')
		return { message: { content: `${warning}\n\nPAWSTACK_PLUGIN_ROOT=${pluginRoot}\n\n${rules}` } }
	})

	amp.on('tool.call', async (event, ctx) => {
		const call = describe(event)
		if (!guarded(call)) return { action: 'allow' }
		const reply = await hook('PreToolUse', { ...call, session_id: event.thread.id }, 10_000)
		const message = reply.message ?? ''

		if (reply.error) {
			notes.set(event.toolUseID, await guardsDown(event.thread.id, reply.error, (text) => ctx.ui.notify(text)))
		} else if (reply.decision === 'deny') {
			return { action: 'reject-and-continue', message }
		} else if (reply.decision === 'ask') {
			const subject = (call.command ?? call.files.join('\n')) || call.tool
			try {
				const approved = await ctx.ui.confirm({
					title: 'Pawstack: allow this action?',
					message: `${subject.slice(0, 2_000)}\n\n${message}`,
					confirmButtonText: 'Allow',
				})
				if (!approved) return { action: 'reject-and-continue', message: `The user declined. ${message}` }
			} catch (error) {
				if (!amp.helpers.isPluginUINotAvailableError(error as Error)) amp.logger.log(`[pawstack] confirm failed: ${error}`)
				return { action: 'reject-and-continue', message: `Nobody could be asked to approve this. ${message}` }
			}
		} else if (reply.decision === 'warn') {
			notes.set(event.toolUseID, message)
		}
		return { action: 'allow' }
	})

	amp.on('tool.result', async (event, ctx) => {
		const collected = [notes.get(event.toolUseID)]
		notes.delete(event.toolUseID)
		const call = describe(event)
		if (event.status === 'done' && guarded(call)) {
			const output = event.output as any
			const text = typeof output === 'string' ? output : typeof output?.output === 'string' ? output.output : ''
			const reply = await hook('PostToolUse', { ...call, response: text.slice(-64_000), session_id: event.thread.id }, 10_000)
			if (reply.error) await guardsDown(event.thread.id, reply.error, (message) => ctx.ui.notify(message))
			collected.push(reply.note)
		}
		const note = collected.filter(Boolean).join('\n')
		return note ? annotate(event, note) : undefined
	})

	amp.on('agent.end', async (event, ctx) => {
		if (event.status !== 'done') return
		let lastText = ''
		let armed = 0
		for (const message of event.messages) {
			if (message.role !== 'assistant') continue
			const texts: string[] = []
			for (const block of message.content) {
				if (block.type === 'text') texts.push(block.text)
				if (block.type === 'tool_use' && armsWake(block.name, block.input)) armed += 1
			}
			if (texts.length) lastText = texts.join('\n')
		}
		const reply = await hook(
			'Stop',
			{
				session_id: event.thread.id,
				prompt: event.message,
				last_assistant_message: lastText,
				session_crons: Array(armed).fill('amp'),
			},
			15_000,
		)
		if (reply.error) await guardsDown(event.thread.id, reply.error, (message) => ctx.ui.notify(message))
		if (reply.continue) return { action: 'continue', userMessage: reply.continue, maxContinuations: 1 }
	})

	amp.on('changes.prompt', async () => {
		const command = await getPython().catch(() => 'python3')
		return { append: `Before pushing, run the Pawstack gate and fix what it reports: \`"${command}" -B "${gate}" pre-pr\`` }
	})
}
