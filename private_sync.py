"""Personal-edition prompts to synchronize known books before closing."""
from pathlib import Path
import hashlib
import json
import queue
import time
import tkinter as tk
from tkinter import ttk,messagebox
from cloud import Cloud
from library import Library,make_bundle,restore_bundle
from uuid import uuid4
from workspace_ui import WorkspaceFeatures
from i18n import tr

class PrivateSync:
    def destroy(self):
        self.save_workspace_state();self._workspace_destroy_snapshot_saved=True
        self._destroying=True
        # Stop native ttk animation timers before the shared workspace cancels
        # Python after callbacks; Tcl's animation scripts are not command IDs.
        for child in list(self.winfo_children()):
            if isinstance(child,tk.Toplevel):child.destroy()
        progress=getattr(self,'reader_cloud_progress',None)
        if progress and progress.winfo_exists():progress.stop()
        # Native ttk timer scripts may be Tcl lists rather than Python command
        # names. Cancel them through Tcl; Tk.destroy cleans registered commands.
        for job in self.tk.splitlist(self.tk.call('after','info')):self.tk.call('after','cancel',job)
        WorkspaceFeatures.destroy(self)

    def ensure_cloud_ui_state(self):
        if hasattr(self,'cloud_status_var'):return
        self.cloud_status_var=tk.StringVar(master=self,value=tr('云端同步就绪'))
        self.cloud_progress_var=tk.DoubleVar(master=self,value=0)
        self.cloud_busy_var=tk.BooleanVar(master=self,value=False)
        self.cloud_account_var=tk.StringVar(master=self,value=tr('未登录'))
        self.cloud_progress_mode_var=tk.StringVar(master=self,value='determinate')
        self.cloud_auto_var=tk.BooleanVar(master=self,value=self.preferences.get('cloud_auto_sync',False))
        self.cloud_library_items=[];self._cloud_signed_in=None;self._cloud_auto_candidates={}
        self._cloud_auto_job=self.after(2000,self._cloud_auto_tick)

    def cloud_account_status(self):
        self.ensure_cloud_ui_state()
        if self._cloud_signed_in is None:
            try:self._cloud_signed_in=bool(Cloud('Google Drive',self.preferences.get('cloud_folder','simple PDF library')).tokens)
            except Exception:self._cloud_signed_in=False
        label=tr('已登录' if self._cloud_signed_in else '未登录')
        if self.cloud_account_var.get()!=label:self.cloud_account_var.set(label)
        return {'signed_in':self._cloud_signed_in,'label':self.cloud_account_var.get()}

    def _run_cloud_job(self,kind,label,work,done=None):
        self.ensure_cloud_ui_state()
        if self.cloud_busy:raise ValueError(tr('云盘操作正在进行，请稍候'))
        self.cloud_status_var.set(label);self.cloud_progress_var.set(0)
        self.cloud_progress_mode_var.set('determinate' if kind in ('file','state') else 'indeterminate')
        self.cloud_busy_var.set(True);self.transfer_events=queue.Queue();self.active_transfer=None
        self._cloud_task_kind=kind
        def worker():
            try:return {'result':work()}
            except Exception as error:return {'error':str(error)}
        def completed(value):
            self.cloud_busy_var.set(False);self.cloud_progress_mode_var.set('determinate')
            if value.get('error'):
                self._cloud_error_epoch=getattr(self,'_cloud_error_epoch',0)+1
                self.cloud_status_var.set(tr('同步失败')+': '+tr(value['error']))
                if kind=='login' or value['error'] in (tr('请先登录云盘'),tr('登录过期，请重新登录')):
                    self._cloud_signed_in=False;self.cloud_account_var.set(tr('未登录'));self._cloud_auto_candidates={}
                return
            self.cloud_progress_var.set(100);self.cloud_status_var.set(tr('同步完成') if kind in ('file','state') else tr('云端书库已更新'))
            if done:done(value.get('result'))
            if not getattr(self,'_destroying',False):self.refresh_tabs()
        try:self.background(worker,completed)
        except Exception:
            self.cloud_busy_var.set(False);raise

    def _publish_cloud_books(self,items,folder,callback=None):
        self.cloud_library_items=items;self.reconcile_cloud_books(items,folder)
        window=getattr(self,'cloud_library_window',None)
        if window and window.winfo_exists() and hasattr(window,'_cloud_view'):window._cloud_view.show_books(items)
        if callback:callback(items)

    def cloud_login(self,callback=None):
        folder=self.preferences.get('cloud_folder','simple PDF library')
        def work():
            client=Cloud('Google Drive',folder);client.login();return client.books()
        def done(items):
            self._cloud_signed_in=True;self.cloud_account_var.set(tr('已登录'));self._publish_cloud_books(items,folder,callback)
        self._run_cloud_job('login',tr('正在等待 Google 登录…'),work,done)

    def cloud_logout(self):
        if self.cloud_busy:raise ValueError(tr('云盘操作正在进行，请稍候'))
        Cloud('Google Drive',self.preferences.get('cloud_folder','simple PDF library')).logout()
        self.ensure_cloud_ui_state();self._cloud_signed_in=False;self.cloud_account_var.set(tr('未登录'))
        self._cloud_auto_candidates={}
        self.cloud_library_items=[];self.cloud_status_var.set(tr('已退出 Google Drive'))
        window=getattr(self,'cloud_library_window',None)
        if window and window.winfo_exists():window._cloud_view.show_books([])

    def refresh_cloud_library(self,callback=None):
        folder=self.preferences.get('cloud_folder','simple PDF library')
        def done(items):
            self._cloud_signed_in=True;self.cloud_account_var.set(tr('已登录'));self._publish_cloud_books(items,folder,callback)
        self._run_cloud_job('refresh',tr('正在刷新云端书库…'),lambda:Cloud('Google Drive',folder).books(),done)

    def sync_identity(self,path,folder=None):
        identity=Library._path_key(path)
        for records in (self.preferences.get('synced_files',{}),self.preferences.get('cloud_sources',{})):
            if not isinstance(records,dict):continue
            for source_path,item in records.items():
                if Library._path_key(source_path)==identity and isinstance(item,dict) and not item.get('deleted') and (folder is None or item.get('folder')==folder):
                    if item.get('id'):return dict(item)
        return None

    def _capture_sync_state(self,key=None):
        from cloud_state import capture_state,content_fingerprint
        self.stash_session();key=key or self.active_tab
        if key not in self.sessions:self.require();raise ValueError(tr('请先打开 PDF'))
        session=dict(self.sessions[key]);doc=session['doc']
        state=capture_state(doc,session['page'],session['scale'],session['view'],session.get('offset',0))
        data=doc.data();cached=getattr(doc,'_cloud_body_fingerprint',None)
        if not cached or cached[0] is not data:
            doc._cloud_body_fingerprint=(data,content_fingerprint(doc))
        body_hash=doc._cloud_body_fingerprint[1]
        state_hash=hashlib.sha256(json.dumps(state,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()
        return {'key':key,'doc':doc,'path':doc.path,'state':state,'body_hash':body_hash,'state_hash':state_hash}

    def _record_sync_result(self,snapshot,folder,item):
        value=dict(item) if isinstance(item,dict) else {}
        value.update(body_hash=snapshot['body_hash'],state_hash=snapshot['state_hash'])
        self.note_cloud_synced(snapshot['path'],folder,value)
        self._cloud_signed_in=True;self.cloud_account_var.set(tr('已登录'));self._cloud_auto_candidates.pop(snapshot['key'],None)
        if folder==self.preferences.get('cloud_folder','simple PDF library') and isinstance(item,dict) and item.get('id'):
            items=[book for book in self.cloud_library_items if book.get('id')!=item['id']]
            items.insert(0,item);self.cloud_library_items=items
            window=getattr(self,'cloud_library_window',None)
            if window and window.winfo_exists():window._cloud_view.show_books(items)

    def sync_pdf_file(self,key=None,on_done=None,folder=None):
        if self.cloud_busy:raise ValueError(tr('云盘操作正在进行，请稍候'))
        payload=self.prepare_cloud_upload(key);snapshot=self._capture_sync_state(payload.get('session_key',key))
        path=payload['path'];folder=folder or self.preferences.get('cloud_folder','simple PDF library')
        # An explicit empty identity creates a new book, even when a Save As
        # copy happens to have the same bytes as an existing cloud document.
        item=self.sync_identity(path,folder) or {};events=queue.Queue()
        def work():
            return Cloud('Google Drive',folder).upload(payload['key'],payload['name'],payload['data'],item=item,progress=lambda sent,total:events.put((sent,total)))
        def done(result):
            if isinstance(result,dict):result=dict(result,page_count=payload['page_count'])
            self._record_sync_result(snapshot,folder,result)
            self.cloud_status_var.set(tr('PDF 文件同步完成')+' · '+path.name)
            if on_done:on_done()
        self._run_cloud_job('file',tr('正在同步 PDF 文件…')+' · '+path.name,work,done);self.transfer_events=events

    def sync_reading_state(self,key=None,on_done=None,folder=None):
        if self.cloud_busy:raise ValueError(tr('云盘操作正在进行，请稍候'))
        snapshot=self._capture_sync_state(key);folder=folder or self.preferences.get('cloud_folder','simple PDF library')
        item=self.sync_identity(snapshot['path'],folder)
        if not item:raise ValueError(tr('请先同步 PDF 文件，再同步进度和书签。'))
        count=item.get('page_count')
        if count and count!=len(snapshot['doc']):raise ValueError(tr('页面结构已更改，请先同步 PDF 文件。'))
        events=queue.Queue()
        def work():return Cloud('Google Drive',folder).sync_state(item,snapshot['state'],progress=lambda sent,total:events.put((sent,total)))
        def done(result):
            # A state-only transfer must not mark unsynced PDF edits as uploaded.
            baseline=item.get('body_hash');value=dict(result) if isinstance(result,dict) else dict(item)
            saved=dict(snapshot,body_hash=baseline)
            self._record_sync_result(saved,folder,value)
            self.cloud_status_var.set(tr('进度和书签同步完成')+' · '+snapshot['path'].name)
            if on_done:on_done()
        self._run_cloud_job('state',tr('正在同步进度和书签…')+' · '+snapshot['path'].name,work,done);self.transfer_events=events

    def sync_now(self,key=None,automatic=False,on_done=None,folder=None):
        if self.cloud_busy:return
        snapshot=self._capture_sync_state(key);folder=folder or self.preferences.get('cloud_folder','simple PDF library')
        item=self.sync_identity(snapshot['path'],folder)
        if not item or not item.get('body_hash') or item['body_hash']!=snapshot['body_hash']:
            return self.sync_pdf_file(snapshot['key'],on_done,folder=folder)
        if item.get('state_hash')!=snapshot['state_hash']:return self.sync_reading_state(snapshot['key'],on_done,folder=folder)
        self.ensure_cloud_ui_state();self.cloud_status_var.set(tr('没有更改，无需同步'))
        if on_done:on_done()

    def set_auto_sync(self,enabled):
        self.ensure_cloud_ui_state();self.cloud_auto_var.set(bool(enabled));self.preferences['cloud_auto_sync']=bool(enabled)
        self._cloud_auto_candidates={};self.save_preferences()
        self.cloud_status_var.set(tr('自动同步已开启' if enabled else '自动同步已关闭'))

    def _cloud_auto_tick(self):
        try:
            if self.preferences.get('cloud_auto_sync') and not self.cloud_busy and self._cloud_signed_in is not False and not getattr(self,'_auto_close_request',None):
                folder=self.preferences.get('cloud_folder','simple PDF library');now=time.monotonic()
                for key,session in list(self.sessions.items()):
                    doc=session['doc'];item=self.sync_identity(doc.path,folder)
                    if not item:continue
                    if doc is self.doc:position=(self.page,self.scale,self.view.get(),round(self.reading_offset(),4))
                    else:position=(session['page'],session['scale'],session['view'],round(session.get('offset',0),4))
                    token=(*position,id(doc._data_cache),doc.dirty)
                    previous=self._cloud_auto_candidates.get(key)
                    if not previous or previous[0]!=token:self._cloud_auto_candidates[key]=(token,now)
                    elif now-previous[1]>=30:
                        self._cloud_auto_candidates[key]=(token,now+30)
                        try:self.sync_now(key,automatic=True)
                        except Exception as error:self.cloud_status_var.set(tr('同步失败')+': '+tr(str(error)))
                        if self.cloud_busy:break
                self._cloud_auto_candidates={key:value for key,value in self._cloud_auto_candidates.items() if key in self.sessions}
        finally:self._cloud_auto_job=self.after(2000,self._cloud_auto_tick)

    def install_reader_cloud_controls(self):
        self.ensure_cloud_ui_state()
        p=self.palette()
        controls=tk.Frame(self.ribbon_strip,bg=p['panel']);controls.pack(side='right',padx=4)
        from home_ui import cloud_image
        self.reader_cloud_button=tk.Button(controls,text=tr('智能同步'),compound='left',relief='flat',borderwidth=0,font=('Segoe UI',9),bg=p['panel'],fg=p['panel_text'],activebackground=p['selection'],activeforeground=p['text'],padx=6,pady=2,command=lambda:self.guard(self.sync_now))
        self.reader_cloud_button._picture=cloud_image(self,p['panel_text']);self.reader_cloud_button.configure(image=self.reader_cloud_button._picture);self.reader_cloud_button.pack(side='left')
        self.reader_cloud_options=tk.Menubutton(controls,text='▾',relief='flat',borderwidth=0,font=('Segoe UI',9),bg=p['panel'],fg=p['panel_text'],activebackground=p['selection'],activeforeground=p['text'],padx=4,pady=2);self.reader_cloud_options.pack(side='left')
        menu=tk.Menu(self.reader_cloud_options,tearoff=False);self.reader_cloud_options.configure(menu=menu);self.reader_cloud_menu=menu
        for label,action in [('智能同步',self.sync_now),('同步 PDF 文件',self.sync_pdf_file),('仅同步进度和书签',self.sync_reading_state)]:menu.add_command(label=tr(label),command=lambda f=action:self.guard(f))
        menu.add_separator();menu.add_checkbutton(label=tr('自动同步'),variable=self.cloud_auto_var,command=lambda:self.set_auto_sync(self.cloud_auto_var.get()))
        menu.add_separator();menu.add_command(label=tr('云端书库'),command=self.cloud_window)
        footer=ttk.Frame(self.status_bar);footer.grid(row=0,column=2,sticky='ew',padx=(12,0))
        self.reader_cloud_status=ttk.Label(footer,textvariable=self.cloud_status_var,width=24,anchor='w',font=('Segoe UI',8));self.reader_cloud_status.pack(side='right')
        self.reader_cloud_progress=ttk.Progressbar(footer,variable=self.cloud_progress_var,length=74,maximum=100)
        self._update_reader_cloud_controls()
        old=getattr(self,'_reader_cloud_busy_trace',None)
        if old:self.cloud_busy_var.trace_remove('write',old)
        self._reader_cloud_busy_trace=self.cloud_busy_var.trace_add('write',lambda *args:self._update_reader_cloud_controls())
        from ui import Tooltip
        tip=Tooltip(self.reader_cloud_status,self.cloud_status_var.get())
        old=getattr(self,'_reader_cloud_status_trace',None)
        if old:self.cloud_status_var.trace_remove('write',old)
        self._reader_cloud_status_trace=self.cloud_status_var.trace_add('write',lambda *args:setattr(tip,'text',self.cloud_status_var.get()))

    def _update_reader_cloud_controls(self):
        button=getattr(self,'reader_cloud_button',None)
        if not button or not button.winfo_exists():return
        busy=self.cloud_busy_var.get();state='disabled' if busy or not self.doc else 'normal'
        button.configure(state=state)
        for index in range(3):self.reader_cloud_menu.entryconfigure(index,state=state)
        bar=self.reader_cloud_progress
        if busy:
            bar.stop();bar.pack(side='right',padx=6);bar.configure(mode=self.cloud_progress_mode_var.get())
            if self.cloud_progress_mode_var.get()=='indeterminate':bar.start(15)
        else:bar.stop();bar.pack_forget()

    def refresh_tabs(self):
        WorkspaceFeatures.refresh_tabs(self)
        if hasattr(self,'cloud_busy_var'):self._update_reader_cloud_controls()

    def open_cloud_book(self,item):
        folder=self.preferences.get('cloud_folder','simple PDF library')
        def work():
            client=Cloud('Google Drive',folder)
            current=next((book for book in client.books() if book.get('id')==item.get('id')),None)
            if not current:raise ValueError(tr('云端文件已删除，请刷新书库。'))
            return client.download(current),client.download_state(current),current
        def done(value):
            data,reading_state,current=value;path,state=self.restore_cloud_copy(data,current,folder)
            if reading_state:
                from cloud_state import validate_state
                reading_state=validate_state(reading_state)
                if reading_state.get('base_sha256')!=hashlib.sha256(path.read_bytes()).hexdigest():
                    self.cloud_status_var.set(tr('云端 PDF 已更新，请重新打开云端文件。'));return
                (path.parent/'reading-state.json').write_text(json.dumps(reading_state,ensure_ascii=False),'utf-8')
                state.update({key:reading_state[key] for key in ('page','zoom','view','offset')})
            self.library.remember(path,**state);self.open(str(path))
            if self.doc and self.doc.path==path:self.cloud_status_var.set(getattr(self.doc,'_cloud_state_warning','') or tr('云端文件已打开'))
            else:self.cloud_status_var.set(tr('文件尚未打开，本地缓存已保留。'))
        self._run_cloud_job('download',tr('正在打开云端文件…'),work,done)

    def register_document(self,document,state):
        warning=None
        metadata=document.path.parent/'reading-state.json'
        if self.cloud_source(document.path) is not None and metadata.is_file():
            from cloud_state import apply_state,validate_state
            try:
                value=validate_state(json.loads(metadata.read_text('utf-8')),len(document))
                state={key:value[key] for key in ('page','zoom','view','offset')}
                apply_state(document,value)
                if document.dirty:document.save(document.path,preserve_original_security=True)
                metadata.unlink()
            except Exception as error:warning=tr('书签未应用')+': '+tr(str(error))
        WorkspaceFeatures.register_document(self,document,state)
        if self.cloud_source(document.path) is not None:
            try:
                snapshot=self._capture_sync_state();record=self.sync_identity(document.path)
                if record and not record.get('body_hash'):
                    self.note_cloud_synced(document.path,record['folder'],dict(record,body_hash=snapshot['body_hash'],state_hash=snapshot['state_hash'],page_count=len(document)))
            except Exception:pass
        document._cloud_state_warning=warning or ''
        if warning:self.cloud_status_var.set(warning)

    def delete_cloud_book(self,item):
        if not messagebox.askyesno(tr('删除云端文件'),tr('永久删除云端文件 {0}？本地缓存会保留。').format(item['name']),parent=getattr(self,'cloud_library_window',None) or self):return
        folder=self.preferences.get('cloud_folder','simple PDF library')
        def done(value):
            self.forget_cloud_item(item,folder);self._publish_cloud_books([book for book in self.cloud_library_items if book.get('id')!=item['id']],folder)
            self.cloud_status_var.set(tr('云端文件已删除，本地缓存保留'))
        self._run_cloud_job('delete',tr('正在删除云端文件…'),lambda:Cloud('Google Drive',folder).delete(item),done)

    def prepare_cloud_upload(self,key=None):
        """Save the live PDF before capturing its file and reading position.

        This runs on the UI thread, before starting any network operation. A
        failed local save therefore cannot upload an older file by accident.
        """
        if self.cloud_busy:raise ValueError(tr('云盘操作正在进行，请稍候'))
        self.stash_session();key=key or self.active_tab
        if key not in self.sessions:self.require();raise ValueError(tr('请先打开 PDF'))
        state=dict(self.sessions[key]);doc=state['doc']
        if doc.dirty or getattr(doc,'ocr_cache',None):
            if self.doc is doc:self.save()
            else:
                doc.save(doc.path,preserve_original_security=True)
                self.refresh_tabs()
            if doc.dirty:raise ValueError(tr('无法保存当前编辑，云端上传已取消。'))
        page=min(max(0,state['page']),len(doc)-1)
        bundle_key,data=make_bundle(doc.path,page,state['scale'],state['view'],state['offset'],page_count=len(doc))
        self.library.remember(doc.path,page,state['scale'],state['view'],state['offset'])
        return {'key':bundle_key,'session_key':key,'name':doc.path.name,'data':data,'path':doc.path,'page':page,
                'zoom':state['scale'],'view':state['view'],'offset':state['offset'],'page_count':len(doc)}
    def cloud_book_label(self,book):
        page=book.get('saved_page');total=book.get('page_count')
        progress=tr('第 {0} 页').format(page if page is not None else '—')
        if page is not None and total is not None:progress+=' / '+str(total)
        return book['name']+'  ·  '+progress+'  ·  '+book.get('modified','')[:10]
    def begin_transfer(self,bar,label):
        if self.cloud_busy:raise ValueError(tr('云盘操作正在进行，请稍候'))
        self.transfer_events=queue.Queue();self.active_transfer=(bar,label);bar.configure(mode='determinate',maximum=100,value=0);label.set(tr('准备上传…'))
    def upload_with_progress(self,cloud,key,name,data):
        events=self.transfer_events
        return cloud.upload(key,name,data,progress=lambda sent,total:events.put((sent,total)))
    def poll_transfer_progress(self):
        events=getattr(self,'transfer_events',None);active=getattr(self,'active_transfer',None)
        if events is None:return
        try:
            while True:
                sent,total=events.get_nowait()
                self.ensure_cloud_ui_state();percent=100*sent/max(1,total)
                self.cloud_progress_var.set(percent)
                message=tr('等待服务器确认…') if sent>=total else tr('正在上传')
                self.cloud_status_var.set(message+f' {percent:.0f}%')
                if active:
                    bar,label=active;percent=100*sent/max(1,total)
                    text=(tr('等待服务器确认…') if sent>=total else tr('正在上传'))+f'  {percent:.0f}% · {sent/1048576:.1f} / {total/1048576:.1f} MB'
                    if bar.winfo_exists():bar.configure(value=percent);label.set(text)
                    self.status.set(text)
        except queue.Empty:pass
    def finish_transfer(self,success=True,error=''):
        active=getattr(self,'active_transfer',None)
        if not active:return
        self.poll_transfer_progress();bar,label=active
        if bar.winfo_exists():
            if success:bar.configure(value=100)
            label.set(tr('上传完成，服务器已确认') if success else tr('上传失败')+': '+error)
        self.status.set(tr('上传完成，服务器已确认') if success else tr('上传失败'));self.active_transfer=None
    def restore_cloud_copy(self,data,item,folder):
        path,state=restore_bundle(data,self.library.directory/'cloud-cache'/uuid4().hex)
        self.preferences.setdefault('cloud_sources',{})[str(path.resolve())]={'id':item['id'],'key':item['key'],'folder':folder}
        self.note_cloud_synced(path,folder,item);return path,state
    def cloud_source(self,path):
        """Look up cache provenance by path, independently of PDF content hashes."""
        identity=Library._path_key(path)
        sources=self.preferences.get('cloud_sources',{})
        if not identity or not isinstance(sources,dict):return None
        for source_path,source in sources.items():
            if isinstance(source,dict) and Library._path_key(source_path)==identity:return source
        return None
    def record_location(self,path):
        # The cached copy is still used for reading and saving; its display
        # location reflects the provider from which it was downloaded.
        return 'Google Drive' if self.cloud_source(path) is not None else str(path)
    def recent_identity(self,path):
        source=self.sync_identity(path) or self.cloud_source(path)
        if source and source.get('id'):return ('cloud',source.get('folder'),source['id'])
        return Library._path_key(path)
    def tab_origin(self,path):
        if self.cloud_source(path) is not None:return '☁ ','Google Drive\n'+Path(path).name
        return '',str(path)
    def forget_cloud_item(self,item,folder):
        paths={str(Path(book['path']).resolve()) for key,book in self.library.books.items() if key+'.spr.zip'==item['key'] and book.get('path')}
        for path,source in self.preferences.get('cloud_sources',{}).items():
            if source['id']==item['id'] and source['folder']==folder:source['deleted']=True;paths.add(path)
        records=self.preferences.get('synced_files',{})
        paths.update(path for path,record in records.items() if record.get('id')==item['id'] and record.get('folder')==folder)
        for path in paths:
            if records.get(path,{}).get('folder')==folder:records.pop(path,None)
        self.save_preferences();self.refresh_tabs()
    def note_cloud_synced(self,path,folder,item=None):
        absolute=str(Path(path).resolve());record=self.sync_identity(path,folder) or {}
        if isinstance(item,dict):
            record.update({key:value for key,value in item.items() if key in ('id','key','name','sha256','page_count','saved_page','modified','state_id','state_modified','body_hash','state_hash')})
            if record.get('id'):record.pop('independent_copy',None)
        record['folder']=folder
        self.preferences.setdefault('synced_files',{})[absolute]=record
        source=self.cloud_source(path)
        if source is not None:source.update(record);source.pop('deleted',None)
        self.save_preferences()
    def inherit_sync_marker(self,old,new):
        # Save As creates an independent file; its first upload must not
        # overwrite the source cloud document's stable ID.
        record=self.sync_identity(old) or self.preferences.get('synced_files',{}).get(str(Path(old).resolve()))
        if record:
            self.note_cloud_synced(new,record['folder'])
            self.preferences['synced_files'][str(Path(new).resolve())]['independent_copy']=True;self.save_preferences()
    def reconcile_cloud_books(self,items,folder):
        by_id={item['id']:item for item in items if item.get('id')}
        by_key={}
        for item in items:by_key.setdefault(item['key'].removesuffix('.spr.zip'),[]).append(item)
        records=self.preferences.setdefault('synced_files',{})
        for key,book in self.library.books.items():
            if not isinstance(book,dict) or not book.get('path'):continue
            path=str(Path(book['path']).resolve());old=records.get(path,{})
            if old.get('folder') and old['folder']!=folder:continue
            if old.get('id'):
                item=by_id.get(old['id'])
                # Keep the downloaded/uploaded PDF version until it is reopened.
                # A refresh must not bless a different remote PDF as our baseline.
                if not item or (old.get('sha256') and item.get('sha256')!=old['sha256']):continue
            else:
                if old.get('independent_copy'):continue
                matches=by_key.get(key.split(':',1)[0],[])
                if len(matches)!=1:continue
                item=matches[0]
            old.update({field:value for field,value in item.items() if field in ('id','key','name','sha256','page_count','saved_page','modified','state_id','state_modified')});old['folder']=folder;records[path]=old
        self.save_preferences()
    def sync_record(self,key):
        if not self.preferences.get('prompt_close_sync',True) or key not in self.sessions:return None
        return self.preferences.get('synced_files',{}).get(str(self.sessions[key]['doc'].path.resolve()))
    def sync_before_close(self,key,finish):
        record=self.sync_record(key)
        if not record:finish();return
        self.stash_session();state=self.sessions[key];doc=state['doc'];path=doc.path;folder=record['folder']
        window=tk.Toplevel(self);window.title(tr('更新云端阅读进度'));window.geometry('640x500');window.transient(self);window.grab_set()
        body=ttk.Frame(window,padding=22);body.pack(fill='both',expand=True)
        ttk.Label(body,text=doc.path.name,font=('Segoe UI',13,'bold'),wraplength=530).pack(anchor='w',pady=(0,12))
        ttk.Label(body,text=tr('关闭前上传最新阅读进度吗？'),wraplength=530).pack(anchor='w')
        ttk.Label(body,text=tr('同步文件夹名称')+': '+folder,wraplength=530).pack(anchor='w',pady=8)
        mode=tk.StringVar(master=self,value='smart')
        for value,label in [('smart','智能同步'),('file','同步 PDF 文件'),('state','仅同步进度和书签')]:ttk.Radiobutton(body,text=tr(label),variable=mode,value=value).pack(anchor='w')
        ttk.Label(body,text=tr('智能同步会检测更改；没有变化时直接关闭。'),wraplength=570).pack(anchor='w',pady=5)
        progress=ttk.Progressbar(body,mode='determinate',variable=self.cloud_progress_var);progress.pack(fill='x',pady=5);ttk.Label(body,textvariable=self.cloud_status_var,wraplength=570).pack(anchor='w')
        actions=ttk.Frame(body);actions.pack(fill='x',pady=5)
        def cancel():progress.stop();window.destroy()
        def close_without():window.destroy();finish()
        def upload():
            def done():
                if window.winfo_exists():window.destroy();finish()
            action={'smart':self.sync_now,'file':self.sync_pdf_file,'state':self.sync_reading_state}[mode.get()]
            action(key,on_done=done,folder=folder)
        upload_button=ttk.Button(actions,text=tr('同步并关闭'),style='Accent.TButton',command=lambda:self.guard(upload));upload_button.pack(side='left',padx=(0,8))
        skip_button=ttk.Button(actions,text=tr('不同步，直接关闭'),command=close_without);skip_button.pack(side='left',padx=8)
        ttk.Button(actions,text=tr('取消，保持打开'),command=cancel).pack(side='left',padx=8)
        def busy_changed(*args):
            if window.winfo_exists():
                value='disabled' if self.cloud_busy_var.get() else 'normal';upload_button.configure(state=value);skip_button.configure(state=value)
        trace=self.cloud_busy_var.trace_add('write',busy_changed)
        window.bind('<Destroy>',lambda event:self.cloud_busy_var.trace_remove('write',trace) if event.widget is window else None,add='+')
        window.protocol('WM_DELETE_WINDOW',cancel);self.theme_dialog(window)
    def close_tab(self,key):
        if self.preferences.get('cloud_auto_sync') and key in self.sessions:
            record=self.sync_identity(self.sessions[key]['doc'].path)
            if record:return self.request_auto_close([key])
        if not self.sync_record(key):return WorkspaceFeatures.close_tab(self,key)
        if self.cloud_busy:return WorkspaceFeatures.close_tab(self,key)
        self.stash_session();doc=self.sessions[key]['doc']
        if doc.dirty:
            choice=messagebox.askyesnocancel(tr('未保存的修改'),tr('关闭前保存 {0} 的编辑吗？').format(doc.path.name),parent=self)
            if choice is None:return
            if choice:
                self.activate_tab(key);self.save()
                if doc.dirty:return
            else:
                # The user chose to discard; do not save those edits through
                # a subsequent full-file synchronization prompt.
                dirty=doc.dirty;doc.dirty=False
                try:return WorkspaceFeatures.close_tab(self,key)
                finally:doc.dirty=dirty
        def finish():
            dirty=doc.dirty;doc.dirty=False
            try:WorkspaceFeatures.close_tab(self,key)
            finally:doc.dirty=dirty
        self.sync_before_close(key,finish)
    def close_with_sync(self):
        if self.preferences.get('cloud_auto_sync'):
            linked=[key for key,state in self.sessions.items() if self.sync_identity(state['doc'].path)]
            dirty=[state['doc'].path.name for key,state in self.sessions.items() if key not in linked and state['doc'].dirty]
            if dirty and not messagebox.askyesno(tr('未保存的修改'),tr('以下文件有未保存修改，仍然退出？')+'\n\n'+'\n'.join(dirty),parent=self):return
            discarded={key:state['doc'].data() for key,state in self.sessions.items() if key not in linked and state['doc'].dirty}
            return self.request_auto_close(linked,exit_app=True,discarded=discarded)
        if self.cloud_busy:messagebox.showinfo(tr('云端书库'),tr('云盘操作正在进行，请稍候'),parent=self);return
        if not self.confirm_close_workspace():return
        if any(session['doc'].dirty for session in self.sessions.values()):
            # confirm_close_workspace explicitly approved discarding unsaved
            # edits; a subsequent smart sync must not save them implicitly.
            self.remember();self.cancel_render_jobs();self.destroy();return
        queue=[key for key in self.sessions if self.sync_record(key)]
        def next_book():
            if queue:self.sync_before_close(queue.pop(0),next_book)
            else:self.remember();self.cancel_render_jobs();self.destroy()
        next_book()

    def request_auto_close(self,keys,exit_app=False,discarded=None):
        self.ensure_cloud_ui_state()
        if getattr(self,'_auto_close_request',None):return
        self._auto_close_request={'keys':list(keys),'exit':exit_app,'error_epoch':getattr(self,'_cloud_error_epoch',0),'discarded':discarded or {}}
        self.advance_auto_close()

    def advance_auto_close(self):
        try:self._advance_auto_close()
        except Exception as error:
            self._auto_close_request=None
            if not getattr(self,'_destroying',False):self.cloud_status_var.set(tr('同步失败')+': '+tr(str(error)))

    def _advance_auto_close(self):
        request=getattr(self,'_auto_close_request',None)
        if request is None or getattr(self,'_destroying',False):return
        if request['error_epoch']!=getattr(self,'_cloud_error_epoch',0):
            self._auto_close_request=None;return
        if self.cloud_busy:
            self._auto_close_job=self.after(100,self.advance_auto_close);return
        if not request['keys']:
            if request['exit']:
                # Include tabs or edits made while the last transfer was running.
                dirty=[]
                for key,state in self.sessions.items():
                    doc=state['doc'];record=self.sync_identity(doc.path)
                    if record:
                        snapshot=self._capture_sync_state(key)
                        if doc.dirty or record.get('body_hash')!=snapshot['body_hash'] or record.get('state_hash')!=snapshot['state_hash']:request['keys'].append(key)
                    elif doc.dirty and request['discarded'].get(key)!=doc.data():dirty.append(doc.path.name)
                if request['keys']:
                    self._auto_close_job=self.after_idle(self.advance_auto_close);return
                if dirty and not messagebox.askyesno(tr('未保存的修改'),tr('以下文件有未保存修改，仍然退出？')+'\n\n'+'\n'.join(dirty),parent=self):
                    self._auto_close_request=None;return
            self._auto_close_request=None
            if request['exit']:self.cancel_render_jobs();self.destroy()
            return
        key=request['keys'][0]
        if key not in self.sessions:
            request['keys'].pop(0);self._auto_close_job=self.after_idle(self.advance_auto_close);return
        doc=self.sessions[key]['doc'];record=self.sync_identity(doc.path)
        try:
            # Save local bookmarks as well, even when smart sync needs only JSON.
            if doc.dirty or getattr(doc,'ocr_cache',None):
                if self.doc is doc:self.save()
                else:doc.save(doc.path,preserve_original_security=True)
                if doc.dirty:raise ValueError(tr('无法保存当前编辑，云端上传已取消。'))
            snapshot=self._capture_sync_state(key)
            if not record or (record.get('body_hash')==snapshot['body_hash'] and record.get('state_hash')==snapshot['state_hash']):
                request['keys'].pop(0)
                if not request['exit']:WorkspaceFeatures.close_tab(self,key)
                self._auto_close_job=self.after_idle(self.advance_auto_close);return
            if self._cloud_signed_in is False:
                self.cloud_status_var.set(tr('未登录，文件保持打开；登录后可重试关闭。'));self._auto_close_request=None;return
            self.sync_now(key,automatic=True,folder=record['folder'])
            self._auto_close_job=self.after(100,self.advance_auto_close)
        except Exception as error:
            self.cloud_status_var.set(tr('同步失败')+': '+tr(str(error)));self._auto_close_request=None

