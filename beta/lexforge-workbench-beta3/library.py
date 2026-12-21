"""中文指令台，共用反重力指令库。只向面板返回指令，不传历史正文。"""
from pathlib import Path
import json,tomllib,re,time,uuid,msvcrt,os,datetime
from contextlib import contextmanager
home=Path.home()
base=Path(__file__).resolve().parent
server=base/'server'
store=home/'.zh-assist/sidebar/user_store.json'
codex=home/'.codex'
def read(p):
    return json.loads(p.read_text('utf-8-sig'))
py=read(Path(__file__).with_name('pinyin.json'))
def spell(title):
    words=[py.get(c,c.lower()) for c in title if c.isalnum()]
    return ''.join(words)+' '+''.join(w[:1] for w in words)+' '+title.replace('行业','hangye').replace('银行','银hang')
ZH={}
def skills():
    lang=read(server/'skill_i18n.json')
    config=tomllib.loads((codex/'config.toml').read_text('utf-8-sig')) if (codex/'config.toml').exists() else {}
    disabled={str(Path(x['path']).resolve()).lower() for x in config.get('skills',{}).get('config',[]) if not x.get('enabled',True) and 'path' in x}
    roots=[codex/'skills',home/'.agents/skills',codex/'skills/.system']
    plugins=config.get('plugins',{}).copy()
    for plugin in ('google-drive','pages','plugin-management','sites','video-tool','work-pets'):
        plugins.setdefault(plugin+'@openai-curated-remote',{})
    for k,v in plugins.items():
        if not v.get('enabled',True) or not re.fullmatch(r'[\w.-]+@[\w.-]+',k):continue
        name,market=k.split('@')
        if name in ('.','..') or market in ('.','..'):continue
        dirs=list((codex/'plugins/cache'/market/name).glob('*/skills'))
        if dirs:roots.append(max(dirs,key=lambda f:f.stat().st_mtime_ns))
    seen=set()
    for root in roots:
        for f in sorted(root.glob('*/SKILL.md')):
            try:
                if str(f.resolve()).lower() in disabled or str(f.parent.resolve()).lower() in disabled:continue
                with f.open(encoding='utf-8-sig',errors='replace') as fp:md=fp.read(6000).split('\n---')[0]
            except OSError:continue
            def field(k):
                m=re.search(r'(?m)^'+k+r':[ \t]*(.+)$',md)
                return m[1].strip(' "\'') if m else ''
            name=field('name') or f.parent.name
            if name in seen or not re.fullmatch(r'[\w.-]+',name):continue
            seen.add(name)
            info=lang.get(name,{})
            if name in ZH:
                group,title,desc=ZH[name]
                info=dict(group=group,title=title,description=desc)
            yield dict(id='skill:'+name,group=info.get('group',''),title=info.get('title',name),description=info.get('description') or field('description')[:180],tags=[name],template='$'+name+' {{补充要求|}}')
def load():
    d=read(store) if store.exists() else shared()._load_store()
    if not all(isinstance(d.get(k),list) for k in ('custom','favorites','categories','recent')) or not d.get('store_rev'):raise ValueError('指令库格式异常，未写入')
    return d
def catalog(d):
    items=[]
    cfg=tomllib.loads((codex/'config.toml').read_text('utf-8-sig')) if (codex/'config.toml').exists() else {}
    colab=cfg.get('mcp_servers',{}).get('colab-proxy-mcp',{})
    prompts={'grill-me':'先逐项追问关键事实、目标和限制，确认后再起草。','plan':'先列出步骤和风险，等我确认再执行。','learn':'请将以下明确指定的偏好保存为长期规则，避免记录敏感信息。','goal':'持续完成以下目标，交付前逐项验证。','browser':'请使用浏览器完成以下网页任务。','schedule':'请创建以下提醒或定时任务，核实时间和创建结果。','teamwork':'请安排多个智能体分工协作并汇总复核结果。','plugin':'请处理以下插件需求，安装前检查来源、兼容性和权限。','btw':'请简短回答以下旁支问题。'}
    for kind,rows in [('预设',read(server/'presets.json')),('自定义',d['custom']),('技能',skills())]:
        for row in rows:
            k=row['id'];title=row['title'];t=row['template']
            exclusive=False
            if kind=='预设':
                t=re.sub(r'^/[\w-]+\s*','',t)
                if k=='slash:compact':t='请将当前对话整理为精简交接摘要，分列已确认事实、待核实事项、重要文件和下一步。'
                if k=='slash:boost':t='请严谨分析，列出结论、依据和不确定性，并复核关键细节。\n{{任务说明|}}'
                if k=='legal:pkulaw-cases':t=t.split('- 控费要求')[0]+'- 如需消耗积分，先说明查询范围并征得同意。逐案核对法院、案号、日期、裁判要旨和原文出处。'
                if k in ('system:quota-monitor','system:cn-titles'):exclusive=True
                if k=='legal:citation-check':t+='\n调用付费工具前请先征得同意。'
                if k.startswith('search:'):t+='\n请勿外发私密材料，付费或积分查询先确认。'
            if kind=='自定义':
                exclusive=bool(re.match(r'^/[\w-]+',t))
                for skill in ('external-ai-hub','delegate-workbuddy'):
                    if skill in t and not (codex/'skills'/skill/'SKILL.md').is_file():exclusive=True
                if 'external-ai-hub' in t or 'delegate-workbuddy' in t:
                    title=title.replace('免费模型代写 / 整理（0 积分）','代写 / 整理').replace('零额试跑','试跑').replace('可用模型','模型清单')
                    t=t.replace('external-ai-hub_hub','external-ai-hub').replace('反重力','Codex')
                    if '{{' in t:t+='\n仅处理明确指定的任务和已获准外发的材料。任务或目录不明确时先确认，不自动上传当前对话。'
            row=row.copy()
            if k.startswith('custom:colab-') and not colab.get('enabled',bool(colab)):
                exclusive=True
                row['description']='当前配置未启用 Colab 连接服务，仅供查看。'
            if k in ('skill:create-statusline','skill:review-agent','skill:match-settings-to-the-task'):
                exclusive=True
                row['description']='当前桌面会话未提供此技能。'+row['description']
            if k.startswith('custom:legal-docx-'):t=t.replace(r'\n','\n')
            if k.startswith('slash:') or k=='workflow:btw':
                action=prompts.get(k.split(':')[1])
                if action:
                    label=t.split('{{')[-1].split('|')[0]
                    t=action+'\n{{'+label+'|}}'
                    row['description']=action
                if k=='workflow:btw':title='简短回答旁支问题'
            row['description']=row.get('description','').replace('反重力','Codex')
            if k=='custom:ext-ai-open-hub':row['description']='管理外部接口、测试连接和试用模型。'
            tags=' '.join(map(str,row.get('tags') or []))
            group=d.get('group_overrides',{}).get(k,row.get('group',''))
            items.append(dict(id=k,title=title,group=group,kind=kind,template=t,desc=row.get('description','')[:180],exclusive=exclusive,keys=' '.join([spell(title),tags,spell(tags),row.get('slash','')])))
    return dict(items=items,rev=d['store_rev'],categories=[{'id':x['id'],'label':x['label']} for x in d['categories']],favorites=d['favorites'],recent=[r['id'] for r in d['recent'] if 'id' in r],hidden=d.get('hidden',[]))

# 复用反重力的持久化逻辑，不启动其服务或调用新会话工具。
import importlib.util,asyncio
backend=None
def shared():
    global backend
    if backend is None:
        spec=importlib.util.spec_from_file_location('shared_commands',server/'server.py')
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module._DATA_DIR=store.parent
        module._build_full_payload=lambda *a,**kw: {'ok':True}
        backend=module
    return backend
def panel(d):
    raw=read(server/'presets.json')+d['custom']
    orig={x['id']:x for x in raw}
    lang=read(server/'skill_i18n.json')
    out=dict(ok=True,presets=[],skills=[],custom=[],favorites=d['favorites'],recent=[dict(id=x['id']) for x in d['recent'] if x.get('id')],categories=d['categories'],hidden=d.get('hidden',[]),group_overrides=d.get('group_overrides',{}),hide_dev=d.get('hide_dev',False),store_rev=d['store_rev'])
    for it in catalog(d)['items']:
        k=it['id'];is_skill=it['kind']=='技能';custom=it['kind']=='自定义'
        base=lang.get(k[6:],{}) if is_skill else orig[k]
        group=it['group'] or 'system'
        title=it['title']
        desc=it['desc']
        if custom and not desc:desc='个人指令 · 点击预览内容'
        if k=='slash:compact':title='整理对话摘要';desc='提炼已确认事实、待核实事项和后续工作'
        if is_skill and k[6:] in ZH:base={}
        badge='仅参考' if it['exclusive'] else ('技能' if is_skill else base.get('badge') or it['kind'])
        if k.startswith(('custom:ext-ai-', 'custom:wb-')):badge='外部服务'
        if k=='legal:pkulaw-cases':badge='积分'
        it.update(group=group,title=title,description=desc,sub=base.get('sub',''),badge=badge,icon=base.get('icon') or ('🧩' if is_skill else '⭐'),is_custom=custom,is_skill=is_skill,is_dev=bool(base.get('is_dev')),needs_input='{{' in it['template'],tags=base.get('tags') or [],slash=('$'+k[6:] if is_skill else base.get('slash','') if custom else ''))
        out['skills' if is_skill else 'custom' if custom else 'presets'].append(it)
    return out

ops={'cmd_clear_recent','cmd_load_state','cmd_toggle_favorite','cmd_record_usage','cmd_save_custom','cmd_delete_custom','cmd_toggle_hide','cmd_set_hide_dev','cmd_move_item_group','cmd_save_categories','cmd_reset_categories','cmd_export_backup','cmd_import_backup'}
def command(a):
    op=a['op']
    if op not in ops:raise ValueError('未知操作')
    d=load()
    if op=='cmd_load_state':return panel(d)
    args=json.loads(a['payload'])
    if op!='cmd_export_backup' and a.get('rev')!=d['store_rev']:raise ValueError('共享库已更新，请先刷新再操作。')
    if op=='cmd_record_usage':args['preview']=''
    if op=='cmd_import_backup':
        obj=json.loads(args['backup_json'])
        if obj.get('schema')!='quick-commands-backup-v2' or not all(isinstance(obj.get(x),list) for x in ('custom','categories','favorites','hidden')):raise ValueError('请使用完整的快捷指令台备份')
        seen=set()
        for x in obj['custom']:
            k=x.get('id','')
            if not k.startswith('custom:') or k in seen or not all(isinstance(x.get(f),str) and x[f].strip() for f in ('title','template')) or not isinstance(x.get('tags',[]),list):raise ValueError('备份包含不兼容的模板')
            seen.add(k)
        if not obj['categories'] or not all(isinstance(c,dict) and c.get('id') and c.get('label') for c in obj['categories']):raise ValueError('分类格式错误')
    if op=='cmd_save_custom' and args.get('cmd_id') and not any(x['id']==args['cmd_id'] for x in d['custom']):raise ValueError('模板已变化，请刷新')
    api=shared()
    if api._load_store()['store_rev']!=d['store_rev']:raise ValueError('共享库已变化，请刷新。')
    result=asyncio.run(getattr(api,op)(**args))
    if result.is_error:raise ValueError(result.structured_content.get('error','操作未完成'))
    if op=='cmd_export_backup':return result.structured_content
    fresh=load()
    if op in ('cmd_clear_recent','cmd_record_usage','cmd_toggle_favorite'):
        return dict(ok=True,recent=[dict(id=r['id']) for r in fresh['recent']],favorites=fresh['favorites'],store_rev=fresh['store_rev'])
    return panel(fresh)
