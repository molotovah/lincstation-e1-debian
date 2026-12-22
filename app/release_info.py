"""Used by the GitHub build: tie the app to the Linux images made with it."""
import hashlib,json,sys
from pathlib import Path
version,package=sys.argv[1],Path(sys.argv[2])
info={'version':version.replace('/','-'),'sha256':hashlib.sha256(package.read_bytes()).hexdigest(),'bytes':package.stat().st_size}
Path(__file__).with_name('release.json').write_text(json.dumps(info)+'\n')
print(info)
