import os
import sys
from pathlib import Path

from mpd import MPDClient

track = Path(sys.argv[1]).resolve(strict=True)
client = MPDClient()
client.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], "mpd/socket"))
library = Path(client.config()["music_directory"])

for song in client.playlistinfo():
    if library / song["file"] == track:
        song_id = song["id"]
        break
else:
    song_id = client.addid(f"file://{track}")

client.playid(song_id)
client.disconnect()
os.execlp("rmpc", "rmpc")
