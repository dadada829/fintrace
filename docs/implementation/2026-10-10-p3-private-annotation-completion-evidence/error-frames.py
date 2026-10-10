"""只返回公开程序名与行号，私有异常消息和源码上下文不回传。"""
import json
import re
from pathlib import Path

error=json.loads(Path('/private/annotation-ai-draft-v5/private-error.json').read_bytes())
frames=re.findall(r'File "([^"]+)", line (\d+), in ([^\n]+)',error['traceback'])
print(json.dumps({'frames':[{'file':Path(p).name,'line':int(n),'function':f} for p,n,f in frames if '/tools/scripts/' in p], 'private_content_returned':False}))
