// Stop. E12: never end a turn waiting on something that will not wake you.
import { readInput, pass } from './lib.mjs';

const input = readInput();
if (input.stop_hook_active) pass();

const text = String(input.last_assistant_message || '');
const waiting = /\b(waiting (on|for)|will (report|let you know|check back)|once it (finishes|returns|completes)|when it (finishes|completes)|still running|I'll (report|update) (back|when))\b/i;
if (!waiting.test(text)) pass();

const count = (v) => (Array.isArray(v) ? v.length : v && typeof v === 'object' ? Object.keys(v).length : 0);
if (count(input.background_tasks) + count(input.session_crons) > 0) pass();

process.stdout.write(
  JSON.stringify({
    decision: 'block',
    reason:
      'E12: the reply says you are waiting, but no background task or schedule is armed to wake you. ' +
      'Start the job in background with a timeout and a stall check, or arm a durable schedule, or say plainly that nothing is pending.',
  }),
);
process.exit(0);
