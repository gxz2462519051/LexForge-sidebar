import os
from pathlib import Path
_iso = os.environ.get('LEXFORGE_TEST_PROFILE')
if _iso:
    _test_home = Path(_iso).resolve()
    os.environ.update(USERPROFILE=str(_test_home), HOME=str(_test_home), CODEX_HOME=str(_test_home / '.codex'))
"""本地 stdio 服务。仅向当前会话提供指令面板。"""
from pathlib import Path
import base64,json,sys
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import library
icon='data:image/svg+xml;base64,'+base64.b64encode((root/'tray.svg').read_bytes()).decode()
icons=[dict(src=icon,mimeType='image/svg+xml')]
title='LexForge · 法律工作台〔测试版〕'
uri='ui://lexforge-workbench-beta/tray-v503.html'
mime='text/html;profile=mcp-app'
meta={'ui':{'resourceUri':uri,'visibility':['app']},'openai/ui':{'entrypoints':[{'type':'thread'}]}}
tool=dict(name='quick_tray',title=title,icons=icons,description='在本次会话打开共享快捷指令与本机技能',inputSchema=dict(type='object',properties={},additionalProperties=False),annotations=dict(readOnlyHint=True,openWorldHint=False),_meta=meta)
manage=dict(name="tray_library",title="本地指令库",description="按用户操作加载和更新本地共享指令库",inputSchema=dict(type="object",properties={k:dict(type="string") for k in ("op","rev","payload")},required=["op"],additionalProperties=False),_meta={"ui":{"visibility":["app"]}})
prefs_tool = dict(name='lex_preferences', title='界面偏好',
    description='仅供面板保存非敏感显示选项',
    inputSchema=dict(type='object',properties={'payload':{'type':'string'}},additionalProperties=False),
    _meta={'ui':{'visibility':['app']}})


def pref_result(params):
    folder = str(Path(__file__).resolve().parent / 'server')
    if folder not in sys.path:
        sys.path.insert(0, folder)
    from lexprefs import preferences
    result = preferences('Codex', (params.get('arguments') or {}).get('payload',''))
    return dict(content=[dict(type='text', text=result.get('error','完成'))],structuredContent=result)


def handle(m,a):
    if m=='initialize':return dict(protocolVersion=a.get('protocolVersion','2025-06-18'),capabilities=dict(resources={},tools={}),serverInfo=dict(name='lexforge-workbench-beta',title=title,version='0.5.0-beta.3',icons=icons))
    if m=='tools/call' and a.get('name')=='lex_preferences':return pref_result(a)
    if m=='tools/list':return dict(tools=[tool,manage,prefs_tool])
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
