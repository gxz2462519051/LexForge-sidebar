"""本地 stdio 服务。仅向当前会话提供指令面板。"""
from pathlib import Path
import base64,json,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import library
icon='data:image/svg+xml;base64,'+base64.b64encode((root/'tray.svg').read_bytes()).decode()
icons=[dict(src=icon,mimeType='image/svg+xml')]
title='MaomaoLaw · 法律工作台'
uri='ui://cn-quick-tray/tray-v31.html'
mime='text/html;profile=mcp-app'
meta={'ui':{'resourceUri':uri,'visibility':['app']},'openai/ui':{'entrypoints':[{'type':'thread'}]}}
tool=dict(name='quick_tray',title=title,icons=icons,description='在本次会话打开共享快捷指令与本机技能',inputSchema=dict(type='object',properties={},additionalProperties=False),annotations=dict(readOnlyHint=True,openWorldHint=False),_meta=meta)
manage=dict(name="tray_library",title="本地指令库",description="按用户操作加载和更新本地共享指令库",inputSchema=dict(type="object",properties={k:dict(type="string") for k in ("op","rev","payload")},required=["op"],additionalProperties=False),_meta={"ui":{"visibility":["app"]}})
def handle(m,a):
    if m=='initialize':return dict(protocolVersion=a.get('protocolVersion','2025-06-18'),capabilities=dict(resources={},tools={}),serverInfo=dict(name='cn-quick-tray',title=title,version='0.2.0',icons=icons))
    if m=='tools/list':return dict(tools=[tool,manage])
    if m=='tools/call' and a.get('name')=='quick_tray' and not a.get('arguments'):
        return dict(content=[dict(type='text',text=title)],structuredContent={'ready':True})
    if m=='tools/call' and a.get('name')=='tray_library':
        try:
            data=library.command(a.get('arguments') or {})
            return dict(content=[dict(type='text',text='完成')],structuredContent=data)
        except Exception as e:
            msg=str(e) if type(e) is ValueError else '无法更新共享指令库，请核对权限或刷新重试'
            return dict(content=[dict(type='text',text=msg)],isError=True)
    if m=='resources/list':return dict(resources=[dict(uri=uri,name=title,mimeType=mime)])
    if m=='resources/templates/list':return dict(resourceTemplates=[])
    if m=='resources/read' and a.get('uri')==uri:
        return dict(contents=[dict(uri=uri,mimeType=mime,text=(root/'tray.html').read_text('utf-8-sig'),_meta={'ui':{'prefersBorder':False}})])
    if m=='ping':return {}
    raise KeyError()
if __name__=='__main__':
    for line in sys.stdin:
        out=dict(jsonrpc='2.0',id=None)
        try:
            req=json.loads(line)
            if 'id' not in req:continue
            out['id']=req['id']
            out['result']=handle(req['method'],req.get('params') or {})
        except KeyError:out['error']=dict(code=-32601,message='Unavailable')
        except Exception:out['error']=dict(code=-32603,message='Request failed')
        print(json.dumps(out),flush=True)
