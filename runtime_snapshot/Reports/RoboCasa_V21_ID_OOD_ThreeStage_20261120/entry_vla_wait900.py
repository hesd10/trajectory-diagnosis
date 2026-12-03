"""Startup-only adapter: VLA readiness 300 -> 900 seconds; no Planner changes."""
import rpent.robots.runtime as runtime
import collection_entry

original_wait = runtime.wait_for_ready
def wait(client, *, timeout_s=300.0, poll_interval_s=.5, daemon=None):
    if daemon is not None and daemon.name == 'vla_server':
        assert timeout_s == 300.0
        timeout_s = 900.0
    return original_wait(client, timeout_s=timeout_s, poll_interval_s=poll_interval_s, daemon=daemon)

if __name__ == '__main__':
    runtime.wait_for_ready = wait
    try: raise SystemExit(collection_entry.main())
    finally: runtime.wait_for_ready = original_wait
