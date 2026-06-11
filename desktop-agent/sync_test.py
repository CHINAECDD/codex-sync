import asyncio, sys, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import config
from codex_monitor import get_threads_from_state, read_session_events, get_thread_rollout_path
from sync_client import SyncClient

threads = get_threads_from_state(config.STATE_DB)
print('Found ' + str(len(threads)) + ' threads')

async def do_sync():
    client = SyncClient()
    ok = await client.authenticate('a@b.com', 'abc')
    print('Auth: ' + str(ok))
    if not ok:
        return

    for t in threads:
        tid = t['id']
        rp = get_thread_rollout_path(t)
        if not rp or not Path(rp).exists():
            continue
        events = read_session_events(rp)
        if events:
            print('Syncing ' + tid[:12] + ': ' + str(len(events)) + ' events...', end=' ')
            result = await client.upload_events(tid, events)
            acc = str(result.get('accepted', 0))
            print('accepted=' + acc)

    print('Sync complete')

asyncio.run(do_sync())
