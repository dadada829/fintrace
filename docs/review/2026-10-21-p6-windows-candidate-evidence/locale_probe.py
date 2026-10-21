import ctypes,json,locale,subprocess,sys
from pathlib import Path
checks={}
for kind in ('user','groups'):
 b=subprocess.check_output(['C:/Windows/System32/whoami.exe','/'+kind,'/fo','csv','/nh'])
 valid={}
 for enc in ('utf-8',locale.getencoding(),'oem'):
  try:b.decode(enc);valid[enc]=True
  except UnicodeDecodeError:valid[enc]=False
 checks[kind]=valid
Path(sys.argv[1]).write_text(json.dumps({'utf8_mode':sys.flags.utf8_mode,'preferred':locale.getpreferredencoding(False),'locale':locale.getencoding(),'native_acp':ctypes.windll.kernel32.GetACP(),'native_oem':ctypes.windll.kernel32.GetOEMCP(),'checks':checks})+'\n',encoding='utf-8')
