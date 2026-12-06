"""Assemble a verified distribution from protected payload + official runtime."""
import base64,hashlib,json,os,re,shutil,sys,tempfile,urllib.request
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
sha=lambda b:hashlib.sha256(b).hexdigest()
payload,output=Path(sys.argv[1]),Path(sys.argv[2]);output.mkdir(parents=True,exist_ok=True)
expected=json.loads(Path('release.json').read_text())
if sha(payload.read_bytes())!=expected['payloadSha256']:raise RuntimeError('Payload integrity failed')
with ZipFile(payload) as z:
 m=json.loads(z.read('payload.json'));v=m['version'];assert re.fullmatch(r'\d+\.\d+\.\d+',v) and v==expected['version']
 with tempfile.TemporaryDirectory() as tmp:
  tmp=Path(tmp);runtime=tmp/'runtime.zip'
  if os.getenv('DECK_RUNTIME_ZIP'):shutil.copyfile(os.environ['DECK_RUNTIME_ZIP'],runtime)
  else:urllib.request.urlretrieve('https://github.com/electron/electron/releases/download/v'+m['runtime']+'/electron-v'+m['runtime']+'-win32-x64.zip',runtime)
  assert sha(runtime.read_bytes())==m['runtimeSha256'],'Runtime integrity failed'
  root=output/('CommunityDeck-'+v+'-Windows-x64');root.mkdir()
  with ZipFile(runtime) as rz:rz.extractall(root)
  patch=json.loads(z.read('exe-patch.json'));exe=bytearray((root/'electron.exe').read_bytes());assert sha(exe)==patch['input'];exe=exe[:patch['size']]+bytes(max(0,patch['size']-len(exe)))
  for block in patch['blocks']:
   b=base64.b64decode(block['data'],validate=True);offset=block['offset'];assert 0<=offset<=len(exe)-len(b);exe[offset:offset+len(b)]=b
  assert sha(exe)==patch['output'];(root/'CommunityDeck.exe').write_bytes(exe)
  for entry in z.namelist():
   if not entry.startswith('files/'):continue
   rel=Path(entry[6:]);assert not rel.is_absolute() and '..' not in rel.parts;dest=root/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(entry))
  for p in root.rglob('*'):
   if p.is_file() and p.relative_to(root).as_posix() not in m['files']:p.unlink()
  for name,digest in m['files'].items():assert sha((root/name).read_bytes())==digest,'File integrity failed: '+name
  archive=output/('Community-Deck-'+v+'-Windows-x64.zip')
  with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=6) as out:
   for name in sorted(m['files']):
    info=ZipInfo(root.name+'/'+name,date_time=(2026,1,1,0,0,0));info.compress_type=ZIP_DEFLATED;info.create_system=3;info.external_attr=0o100644<<16;out.writestr(info,(root/name).read_bytes(),compresslevel=6)
  manifest={'schema':1,'version':v,'file':archive.name,'size':archive.stat().st_size,'sha256':sha(archive.read_bytes())}
  (output/'community-deck-release.json').write_text(json.dumps(manifest,indent=2)+'\n')
  # The installer is already shipped inside the protected archive. Extract only
  # that script for the Windows smoke test, without publishing developer sources.
  b=(root/'resources/app.asar').read_bytes();header=json.loads(b[16:16+int.from_bytes(b[12:16],'little')]);node=header
  for part in ['app','main','update-install.ps1']:node=node['files'][part]
  offset=8+int.from_bytes(b[4:8],'little')+int(node['offset']);(output/'update-install.ps1').write_bytes(b[offset:offset+node['size']])
  print('Verified distribution:',archive.name)
