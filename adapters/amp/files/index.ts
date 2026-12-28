// Pawstack native Amp plugin: registers the compiled skills, injects the always-on rules and
// routes Amp's plugin events through the Python hook engine (hooks/shims/amp.py).
import type { PluginAPI, ThreadMessage, ToolCall, ToolResultEvent, ToolResultResult } from '@ampcode/plugin'
import { spawn } from 'node:child_process'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { isAbsolute, join, resolve } from 'node:path'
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

/** Amp's own record of one call made inside code_exec. Printed text could be about anything, so it is never consulted. */
interface AmpCall {
	type?: string
	toolName?: string
	status?: string
	args?: Record<string, unknown>
	result?: Record<string, unknown>
}

/** Counts what this turn armed that will still wake this thread: a running async subagent, or an enabled schedule or subscription. */
function pendingWakes(messages: ThreadMessage[], threadID: string): number {
	const uses = new Map<string, { name: string; input: Record<string, unknown> }>()
	const wakes = new Map<string, string>()
	const forget = (kind: string) => {
		for (const [id, armed] of wakes) if (armed === kind) wakes.delete(id)
	}
	for (const message of messages) {
		for (const block of message.content) {
			if (block.type === 'tool_use') uses.set(block.id, block)
			// Amp reports a subagent that ended, or an event that arrived, in a user message with the ID on its own line.
			if (message.role === 'user' && block.type === 'text') {
				for (const [, subagent, subscription] of block.text.matchAll(/^(?:ID: (\S+)|Subscription (\S+):.*)$/gm)) wakes.delete(subagent ?? subscription)
			}
			if (block.type !== 'tool_result') continue
			const use = uses.get(block.toolUseID)
			let result: any
			try {
				if (block.status === 'done') result = typeof block.output === 'string' ? JSON.parse(block.output) : block.output
			} catch {} // Plain text confirms nothing.
			if (use?.name === 'subagent_stop' && block.status === 'done') wakes.delete(String(use.input.id))
			if (use?.name === 'Task' && use.input.mode === 'async' && result?.id && result.status === 'running') wakes.set(result.id, 'subagent')
			if (use?.name !== 'code_exec') continue
			const calls: AmpCall[] = Array.isArray(result) ? result.filter((item) => item?.type === 'amp_builtin_call') : []
			// The script may have cancelled something before it failed, so without records nothing of that kind stays confirmed.
			if (!calls.length) {
				for (const [, kind] of String(use.input.code).matchAll(/(?:clear|delete|update)_\w*(schedule|subscription)/g)) forget(kind)
			}
			for (const { toolName = '', status, args, result: wake } of calls) {
				const [, action, kind] = /^(set|create|update|clear|delete)_(?:\w+_)?(schedule|subscription)$/.exec(toolName) ?? []
				// A rejected call changed nothing.
				if (!action || status !== 'done') continue
				if (/update|clear|delete/.test(action)) {
					const target = args?.schedule_id ?? args?.subscription_id
					if (target) wakes.delete(String(target))
					else if (!args?.thread || String(args.thread).includes(threadID)) forget(kind)
				}
				const id = String(wake?.id ?? wake?.subscription_id ?? '')
				if (!wake || !id) continue
				const pending =
					kind === 'schedule'
						? wake.targetThreadID === threadID && wake.runMode === 'existing' && Date.parse(String(wake.nextRunAt)) > Date.now()
						: wake.thread === threadID && !wake.blocked_reason && !wake.waiting_for_reopen
				if (wake.enabled === true && pending) wakes.set(id, kind)
			}
		}
	}
	return wakes.size
}

const MAX_REVIEW_CHARS = 2_000
const MAX_SHIM_CHARS = 16 * 1024 * 1024 // _MAX_STDIN in hooks/shims/amp.py; the margin below covers the paths `hook` adds.
const SECRET_FIELD = /token|secret|passw|key|credential|auth|connection|url|dsn/i

/** The complete action as Markdown for the approval dialog, or undefined when a person could not see all of it. */
function reviewText(call: { tool: string; input: Record<string, unknown>; command?: string; cwd: string }): string | undefined {
	const show = (value: unknown) =>
		(typeof value === 'string' ? value : JSON.stringify(value, (key, nested) => (SECRET_FIELD.test(key) ? '(set, not shown)' : nested)))
			// Hidden characters could make the dialog show something other than what runs.
			.replace(/[\p{Cc}\p{Cf}\u2028\u2029]/gu, (c) => (c === '\n' || c === '\t' ? c : `\\u{${c.codePointAt(0)!.toString(16)}}`))
	let lines: string[]
	if (call.command) {
		lines = [`Directory: ${show(call.cwd || 'unknown')}`, '', show(call.command)]
	} else if ([call.input.query, call.input.sql].some((sql) => typeof sql === 'string' && sql)) {
		lines = [`Tool: ${show(call.tool)}`]
		for (const [name, value] of Object.entries(call.input)) {
			lines.push(`${show(name)}: ${SECRET_FIELD.test(name) ? '(set, not shown)' : show(value)}`)
		}
	} else {
		return undefined
	}
	const text = lines.join('\n')
	if (text.length > MAX_REVIEW_CHARS) return undefined
	const fence = '`'.repeat(Math.max(3, ...[...text.matchAll(/`+/g)].map((run) => run[0].length + 1)))
	return `${fence}\n${text}\n${fence}`
}

/** The packaged rules block, or undefined when rules.md is unreadable, malformed or over the 24 KiB the shim accepts. */
function packagedRules(): string | undefined {
	try {
		const parts = readFileSync(join(pluginRoot, 'rules.md'), 'utf8').split(/^<!-- PAWSTACK:(?:START|END) -->\r?$/m)
		const block = `<!-- PAWSTACK:START -->${parts[1]}<!-- PAWSTACK:END -->`
		return parts.length === 3 && parts[1]?.trim() && Buffer.byteLength(block) <= 24_576 ? block : undefined
	} catch {
		return undefined
	}
}

function quoteForShell(value: string): string {
	return /^(ps51|pwsh)$/i.test(process.env.PAWSTACK_SHELL ?? '') ? `'${value.replaceAll("'", "''")}'` : `'${value.replaceAll("'", `'\\''`)}'`
}

export default async function (amp: PluginAPI) {
	// Empty without a workspace: the home directory is not a project, so its files must not become context or policy.
	const root = amp.system.workspaceRoot ? amp.helpers.filePathFromURI(amp.system.workspaceRoot) : ''
	const notes = new Map<string, string>() // Warnings from tool.call, shown with that call's result.
	const warned = new Set<string>() // Threads already told that guards are down.
	const injectedWithoutPython = new Map<string, string>() // Thread to the first message visible at that time.
	let python: Promise<string> | undefined

	// A failed lookup is retried on the next call, so one slow probe does not leave the guards off.
	const getPython = () =>
		(python ??= findPython().catch((error) => {
			python = undefined
			throw error
		}))

	const hook = async (event: string, payload: Record<string, unknown>, timeoutMs: number): Promise<HookReply> => {
		let interpreter: Promise<string> | undefined
		try {
			interpreter = getPython()
			const { stdout } = await run(await interpreter, ['-B', shim, event], JSON.stringify({ root, cwd: root, ...payload }), timeoutMs)
			return JSON.parse(stdout) as HookReply
		} catch (error) {
			// Only a failed launch has a code. The interpreter is gone, so the next call looks for another.
			if ((error as NodeJS.ErrnoException).code && python === interpreter) python = undefined
			return { error: error instanceof Error ? error.message : String(error) }
		}
	}

	const guardsDown = async (threadID: string, reason: string, notify: (message: string) => Promise<void>): Promise<string> => {
		const message = `[pawstack] Safety guards did NOT run: ${reason}. Treat /careful, /freeze and git rules as advisory and tell the user.`
		amp.logger.log(message)
		if (!warned.has(threadID)) {
			warned.add(threadID)
			await notify(message).catch(() => warned.delete(threadID))
		}
		return message
	}

	const describe = (event: ToolCall) => {
		const shell = amp.helpers.shellCommandFromToolCall(event)
		return {
			tool: event.tool,
			input: event.input,
			command: shell?.command,
			cwd: root ? resolve(root, shell?.dir ?? '.') : shell?.dir && isAbsolute(shell.dir) ? shell.dir : '',
			files: amp.helpers.filesModifiedByToolCall(event)?.map((uri) => amp.helpers.filePathFromURI(uri)) ?? [],
		}
	}
	/** What the guards need before an edit: its targets. File bodies could push the payload over the shim's limit. */
	const preflight = (call: ReturnType<typeof describe>) => {
		if (call.command || !(call.files.length || ['create_file', 'edit_file', 'apply_patch'].includes(call.tool))) return call
		if (call.tool !== 'apply_patch') return { ...call, input: { path: call.input.path } }
		const patch = Object.values(call.input).filter((value) => typeof value === 'string').join('\n')
		return { ...call, input: { patchText: patch.split('\n').filter((line) => line.startsWith('*** ')).join('\n') } }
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
		const contextID = String(visible[0]?.id ?? '')
		const reply = await hook('UserPromptSubmit', { session_id: event.thread.id, prompt: event.message, context_id: contextID }, 15_000)
		if (!reply.error) return reply.context ? { message: { content: reply.context } } : {}

		const warning = await guardsDown(event.thread.id, reply.error, (message) => ctx.ui.notify(message))
		const seen = injectedWithoutPython.get(event.thread.id)
		if (seen !== undefined && (!contextID || contextID === seen)) return {}
		const rules = packagedRules()
		if (!rules) return { message: { content: `${warning}\n\n[pawstack] The packaged rules could not be loaded either.` } }
		injectedWithoutPython.set(event.thread.id, contextID)
		return { message: { content: `${warning}\n\nPAWSTACK_PLUGIN_ROOT=${pluginRoot}\n\n${rules}` } }
	})

	amp.on('tool.call', async (event, ctx) => {
		const call = describe(event)
		if (!guarded(call)) return { action: 'allow' }
		const reply = await hook('PreToolUse', { ...preflight(call), session_id: event.thread.id }, 10_000)
		const message = reply.message ?? ''

		if (reply.error) {
			notes.set(event.toolUseID, await guardsDown(event.thread.id, reply.error, (text) => ctx.ui.notify(text)))
		} else if (reply.decision === 'deny') {
			return { action: 'reject-and-continue', message }
		} else if (reply.decision === 'ask') {
			const review = reviewText(call)
			if (!review) {
				return {
					action: 'reject-and-continue',
					message: `This needs the user's approval, but the approval dialog cannot show all of it. Split it into smaller calls, with the risky step on its own. ${message}`,
				}
			}
			try {
				const approved = await ctx.ui.confirm({
					title: 'Pawstack: allow this action?',
					message: `${review}\n\n${message}`,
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
			// Without the body the edit is still recorded for the end-of-turn check, and its file is read from disk.
			const payload = { ...call, response: text.slice(-64_000), session_id: event.thread.id }
			const oversized = JSON.stringify(payload).length > MAX_SHIM_CHARS - 50_000
			if (oversized) collected.push('[pawstack] This call is too large to check its text for changed gates or thresholds. Review it yourself.')
			const reply = await hook('PostToolUse', oversized ? { ...payload, ...preflight(call), response: '' } : payload, 10_000)
			if (reply.error) collected.push(await guardsDown(event.thread.id, reply.error, (message) => ctx.ui.notify(message)))
			collected.push(reply.note)
		}
		const note = [...new Set(collected.filter(Boolean))].join('\n')
		return note ? annotate(event, note) : undefined
	})

	amp.on('agent.end', async (event, ctx) => {
		if (event.status !== 'done') return
		let lastText = ''
		for (const message of event.messages) {
			if (message.role !== 'assistant') continue
			const texts = message.content.flatMap((block) => (block.type === 'text' ? [block.text] : []))
			if (texts.length) lastText = texts.join('\n')
		}
		const reply = await hook(
			'Stop',
			{
				session_id: event.thread.id,
				prompt: event.message,
				last_assistant_message: lastText,
				session_crons: Array(pendingWakes(event.messages, event.thread.id)).fill('amp'),
			},
			15_000,
		)
		if (reply.error) await guardsDown(event.thread.id, reply.error, (message) => ctx.ui.notify(message))
		if (reply.continue) return { action: 'continue', userMessage: reply.continue, maxContinuations: 1 }
	})

	amp.on('changes.prompt', async () => {
		const command = await getPython().catch(() => 'python3')
		const call = /^(ps51|pwsh)$/i.test(process.env.PAWSTACK_SHELL ?? '') ? '& ' : ''
		return { append: `Before pushing, run the Pawstack gate and fix what it reports: \`${call}${quoteForShell(command)} -B ${quoteForShell(gate)} pre-pr\`` }
	})
}
