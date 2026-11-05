"""Official OAuth 2 + PKCE. Tokens stored only in OS credential vault."""
import base64
import hashlib
import json
import secrets
from pathlib import Path
import sys
import time
import webbrowser
from io import BytesIO
import zipfile
import re
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlencode, urlparse, parse_qs, quote
import keyring
import requests
from library import DATA_DIR
from i18n import tr

PROVIDERS = {
    'Google Drive': {
        'authorize':'https://accounts.google.com/o/oauth2/v2/auth',
        'token':'https://oauth2.googleapis.com/token',
        'scope':'https://www.googleapis.com/auth/drive.appdata',
    },

}
SERVICE = 'Simple PDF reader OAuth'


class Cloud:
    def __init__(self, provider, folder_name='simple PDF library'):
        self.provider = provider
        self.folder_name=self.validate_folder_name(folder_name)
        self.folder_id=None
        self.settings = PROVIDERS[provider]
        DATA_DIR.mkdir(parents=True,exist_ok=True)
        self.config_path = DATA_DIR/'cloud-config.json'
        try: self.config = json.loads(self.config_path.read_text('utf-8'))
        except (FileNotFoundError, ValueError): self.config = {}
        self.client = self.config.get(provider,{})
        directories = [Path(sys.executable).parent,Path(getattr(sys,'_MEIPASS',Path(__file__).parent)),Path(__file__).parent]
        for directory in directories:
            file = directory/'oauth-clients.json'
            if file.is_file():
                values = json.loads(file.read_text('utf-8')).get(provider,{})
                if values.get('client_id'): self.client = values
                break
        stored = keyring.get_password(SERVICE, provider)
        self.tokens = json.loads(stored) if stored else {}

    def configure(self, client_id, client_secret=''):
        if self.client.get('client_id') != client_id.strip(): self.logout()
        self.client = {'client_id':client_id.strip()}
        self.config[self.provider] = self.client
        self.config_path.write_text(json.dumps(self.config,indent=2),encoding='utf-8')
        # Google's desktop client secret is not a password but keep it out of plain config.
        if client_secret: keyring.set_password(SERVICE,self.provider+' client',client_secret)

    def _secret(self):
        value = self.client.get('client_secret') or keyring.get_password(SERVICE,self.provider+' client')
        return {'client_secret':value} if value and self.provider=='Google Drive' else {}

    def _store(self, value):
        if 'refresh_token' not in value and self.tokens.get('refresh_token'):
            value['refresh_token'] = self.tokens['refresh_token']
        value['expires_at'] = time.time()+int(value.get('expires_in',3600))-90
        self.tokens = value
        keyring.set_password(SERVICE,self.provider,json.dumps(value))

    def login(self):
        if not self.client.get('client_id'): raise ValueError('此版本的开发者尚未完成云盘网页登录注册。完成注册并更新程序后即可点击登录，无需用户输入 ID。')
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        state = secrets.token_urlsafe(32)
        answer = {}
        class Callback(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urlparse(self.path)
                values = parse_qs(parsed.query)
                valid = parsed.path=='/callback' and values.get('state')==[state]
                if valid:
                    answer.update({k:v[0] for k,v in values.items()})
                self.send_response(200 if valid else 400)
                self.send_header('Content-Type','text/plain; charset=utf-8')
                self.end_headers()
                self.wfile.write(tr('登录完成，可以关闭此页面。' if valid else '无效的登录回调').encode())
            def log_message(self,*args): pass
        with HTTPServer(('127.0.0.1',0),Callback) as server:
            server.timeout = 1
            redirect = f'http://localhost:{server.server_port}/callback'
            params = {'client_id':self.client['client_id'],'redirect_uri':redirect,
                'response_type':'code','scope':self.settings['scope'],'state':state,
                'code_challenge':challenge,'code_challenge_method':'S256'}
            if self.provider=='Google Drive': params.update(access_type='offline',prompt='consent')
            webbrowser.open(self.settings['authorize']+'?'+urlencode(params))
            deadline = time.time()+180
            while not answer and time.time()<deadline: server.handle_request()
        if answer.get('error'): raise ValueError('云盘登录被取消或拒绝')
        if not answer.get('code'): raise ValueError('登录超时，请重试')
        response = requests.post(self.settings['token'],data={
            'client_id':self.client['client_id'],'code':answer['code'],
            'redirect_uri':redirect,'grant_type':'authorization_code','code_verifier':verifier,
            **self._secret()},timeout=30)
        self._check(response)
        self._store(response.json())

    def _check(self,response):
        if response.ok:return
        try:payload=response.json()
        except (ValueError,TypeError):payload={}
        error=payload.get('error',{}) if isinstance(payload,dict) else {}
        reasons=set()
        if isinstance(error,dict):
            reasons.update(str(v.get('reason','')) for v in error.get('errors',[]) if isinstance(v,dict))
            reasons.update(str(v.get('reason','')) for v in error.get('details',[]) if isinstance(v,dict))
        elif isinstance(error,str):reasons.add(error)
        if reasons & {'SERVICE_DISABLED','accessNotConfigured'}:message=tr('Google Drive API 尚未启用。请在 Google Cloud 项目中启用 Drive API，稍后点击刷新。')
        elif reasons & {'ACCESS_TOKEN_SCOPE_INSUFFICIENT','insufficientPermissions'}:message=tr('Google 授权范围不足。请退出云盘登录，然后重新网页登录并允许应用专用文件夹访问。')
        elif reasons & {'invalid_grant','authError'} or response.status_code==401:message=tr('登录过期，请重新登录')
        elif reasons & {'invalid_client','unauthorized_client'}:message=tr('Google 桌面应用配置无效，请使用更新后的自用版。')
        elif reasons & {'rateLimitExceeded','userRateLimitExceeded','dailyLimitExceeded'}:message=tr('Google 请求额度受限，请稍后重试。')
        elif 'storageQuotaExceeded' in reasons:message=tr('Google Drive 存储空间不足。')
        else:message=tr('云盘请求失败（HTTP {0}）；检查应用配置、权限和网络').format(response.status_code)
        raise ValueError(message)

    def _request(self,method,url,**kwargs):
        if not self.tokens: raise ValueError('请先登录云盘')
        if time.time()>=self.tokens.get('expires_at',0):
            refresh = self.tokens.get('refresh_token')
            if not refresh: raise ValueError('登录过期，请重新登录')
            response = requests.post(self.settings['token'],data={
                'client_id':self.client['client_id'],'refresh_token':refresh,
                'grant_type':'refresh_token',**self._secret()},timeout=30)
            self._check(response)
            self._store(response.json())
        headers = {'Authorization':'Bearer '+self.tokens['access_token']}
        content_type = kwargs.pop('content_type',None)
        if content_type: headers['Content-Type'] = content_type
        response = requests.request(method,url,headers=headers,timeout=120,**kwargs)
        self._check(response)
        return response

    @staticmethod
    def validate_folder_name(value):
        value=value.strip()
        if not value or len(value)>100 or any(ord(c)<32 for c in value):raise ValueError(tr('同步文件夹名称需要 1 到 100 个字符'))
        return value

    def _folder(self,create=False):
        if getattr(self,'folder_id',None):return self.folder_id
        name=getattr(self,'folder_name','simple PDF library');escaped=name.replace('\\','\\\\').replace("'","\\'")
        query="trashed = false and mimeType = 'application/vnd.google-apps.folder' and 'appDataFolder' in parents and name = '"+escaped+"'"
        folders=self._request('GET','https://www.googleapis.com/drive/v3/files',params={'spaces':'appDataFolder','q':query,'fields':'files(id,name)','pageSize':100}).json().get('files',[])
        if folders:self.folder_id=folders[0]['id']
        elif create:
            self.folder_id=self._request('POST','https://www.googleapis.com/drive/v3/files',params={'fields':'id'},json={'name':name,'mimeType':'application/vnd.google-apps.folder','parents':['appDataFolder']}).json()['id']
        return getattr(self,'folder_id',None)

    def _list_cloud_files(self):
        items=[]
        folder=self._folder();default=getattr(self,'folder_name','simple PDF library')=='simple PDF library'
        if not folder and not default:return []
        parents=[]
        if folder:parents.append("'"+folder+"' in parents")
        if default:parents.append("'appDataFolder' in parents")
        types="(mimeType = 'application/zip' or (mimeType = 'application/json' and appProperties has { key='simplePdfState' and value='1' }))"
        params={'spaces':'appDataFolder','q':"trashed = false and "+types+" and ("+' or '.join(parents)+')',
                'fields':'nextPageToken,files(id,name,mimeType,modifiedTime,description,appProperties)','pageSize':100}
        while True:
            value = self._request('GET','https://www.googleapis.com/drive/v3/files',params=params).json()
            items.extend(v for v in value.get('files',[]) if isinstance(v,dict))
            if not value.get('nextPageToken'): break
            params['pageToken'] = value['nextPageToken']
        return items

    @staticmethod
    def _book_record(value):
        item={'id':value.get('id'),'name':value.get('description') or value.get('name',''),
              'key':value.get('name',''),'modified':value.get('modifiedTime','')}
        properties=value.get('appProperties') or {}
        for field,property_key in (('saved_page','savedPage'),('page_count','pageCount')):
            try:number=int(properties.get(property_key,''))
            except (TypeError,ValueError):number=0
            item[field]=number if number>0 else None
        sha=properties.get('documentSha256','')
        if not isinstance(sha,str) or not re.fullmatch('[0-9a-fA-F]{64}',sha):
            match=re.match('([0-9a-fA-F]{64})\\.spr\\.zip$',item['key']);sha=match[1] if match else None
        item['sha256']=sha.lower() if sha else None
        return item

    @staticmethod
    def _modified_key(value):
        try:return datetime.fromisoformat(str(value).replace('Z','+00:00')).timestamp()
        except (ValueError,TypeError,OverflowError,OSError):return 0

    @staticmethod
    def _state_applies(book,state_file):
        properties=state_file.get('appProperties') or {}
        base=properties.get('baseSha256')
        if not book.get('sha256') or not isinstance(base,str) or base.lower()!=book['sha256']:return False
        # A full PDF upload supersedes an earlier sidecar even if its PDF bytes
        # have not changed and only the reading position is newer.
        if book.get('modified') and state_file.get('modifiedTime'):
            try:
                pdf_time=datetime.fromisoformat(book['modified'].replace('Z','+00:00'))
                state_time=datetime.fromisoformat(state_file['modifiedTime'].replace('Z','+00:00'))
                if state_time<pdf_time:return False
            except (TypeError,ValueError):return False
        return True

    def books(self):
        files=self._list_cloud_files();items=[]
        states={}
        for value in files:
            properties=value.get('appProperties') or {}
            if properties.get('simplePdfState')=='1':
                identity=properties.get('bookId');previous=states.get(identity)
                if not previous or self._modified_key(value.get('modifiedTime'))>self._modified_key(previous.get('modifiedTime')):states[identity]=value
        for value in files:
            if value.get('appProperties',{}).get('simplePdfState')=='1' or not value.get('name','').endswith('.spr.zip'):continue
            book=self._book_record(value);state=states.get(book['id'])
            if state and self._state_applies(book,state):
                properties=state.get('appProperties') or {}
                for field,property_key in (('saved_page','savedPage'),('page_count','pageCount')):
                    try:number=int(properties.get(property_key,''))
                    except (TypeError,ValueError):number=0
                    if number>0:book[field]=number
                book.update(state_id=state['id'],state_modified=state.get('modifiedTime',''))
            items.append(book)
        return sorted(items,key=lambda v:self._modified_key(v.get('state_modified') or v['modified']),reverse=True)

    def upload(self,key,name,data,progress=None,item=None):
        if len(data)>200*1024*1024: raise ValueError('单次同步限制 200 MB，请拆分大文件')
        filename = key+'.spr.zip'
        # None retains legacy content-based matching. An explicit empty item
        # creates an independent cloud book, even for identical PDF bytes.
        existing=item if item is not None else next((b for b in self.books() if b['key']==filename),None)
        if existing and not isinstance(existing.get('id'),str):raise ValueError(tr('请先选择云端书籍'))
        metadata = {'name':filename,'description':name}
        properties=self.bundle_properties(data)
        if re.fullmatch('[0-9a-fA-F]{64}',key):properties['documentSha256']=key.lower()
        if properties:metadata['appProperties']=properties
        if not existing: metadata['parents'] = [self._folder(create=True)]
        boundary = 'spr-'+secrets.token_hex(16)
        body = (f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'.encode()+json.dumps(metadata).encode()+
            f'\r\n--{boundary}\r\nContent-Type: application/zip\r\n\r\n'.encode()+data+f'\r\n--{boundary}--\r\n'.encode())
        url = 'https://www.googleapis.com/upload/drive/v3/files'+('/'+quote(existing['id'],safe='') if existing else '')
        response=self._upload_multipart(url,existing,boundary,body,progress=progress)
        try:returned=response.json()
        except (AttributeError,TypeError,ValueError):returned={}
        if not isinstance(returned,dict):returned={}
        value={**metadata,**returned}
        if existing:value.setdefault('id',existing['id'])
        return self._book_record(value)

    @staticmethod
    def bundle_properties(data):
        """Expose small, non-secret progress fields without opening the PDF."""
        try:
            with zipfile.ZipFile(BytesIO(data)) as archive:
                if archive.getinfo('progress.json').file_size>16384:return {}
                manifest=json.loads(archive.read('progress.json'))
            page=int(manifest['page'])
            if manifest.get('version')!=1 or page<0:return {}
            properties={'savedPage':str(page+1)}
            count=int(manifest.get('page_count',0))
            if count>page:properties['pageCount']=str(count)
            return properties
        except (zipfile.BadZipFile,KeyError,ValueError,TypeError,UnicodeError):return {}

    def _upload_multipart(self,url,existing,boundary,body,progress=None):
        if progress:body=ProgressBody(body,progress)
        return self._request('PATCH' if existing else 'POST',url,params={'uploadType':'multipart','fields':'id,name,description,modifiedTime,appProperties'},data=body,
            content_type='multipart/related; boundary='+boundary)

    def sync_state(self,item,state,progress=None):
        """Upload only reading and bookmark JSON, associated with a stable ZIP id."""
        from cloud_state import validate_state,encode_state
        cleaned=validate_state(state)
        identity=item.get('id');sha=item.get('sha256')
        if not isinstance(identity,str) or not identity.strip() or not isinstance(sha,str) or not re.fullmatch('[0-9a-fA-F]{64}',sha):
            raise ValueError(tr('请先同步完整 PDF，再同步进度和书签'))
        if item.get('page_count') is not None and cleaned['page_count']!=item['page_count']:
            raise ValueError(tr('页面数量已改变，请先同步完整 PDF'))
        response=self._request('GET','https://www.googleapis.com/drive/v3/files/'+quote(identity,safe=''),
                               params={'fields':'id,name,description,modifiedTime,appProperties'})
        remote=self._book_record(response.json())
        if remote['id']!=identity or remote.get('sha256')!=sha.lower():
            raise ValueError(tr('云端 PDF 已更新，请重新打开云端文件。'))
        if remote.get('page_count') is not None and cleaned['page_count']!=remote['page_count']:
            raise ValueError(tr('页面数量已改变，请先同步完整 PDF'))
        cleaned.update(book_id=identity,base_sha256=sha.lower());data=encode_state(cleaned)
        candidates=[v for v in self._list_cloud_files() if (v.get('appProperties') or {}).get('simplePdfState')=='1'
                    and (v.get('appProperties') or {}).get('bookId')==identity]
        existing=max(candidates,key=lambda v:self._modified_key(v.get('modifiedTime'))) if candidates else None
        metadata={'name':'simple-pdf-state-'+identity+'.json','mimeType':'application/json',
                  'appProperties':{'simplePdfState':'1','bookId':identity,'baseSha256':sha.lower(),
                                   'savedPage':str(cleaned['page']+1),'pageCount':str(cleaned['page_count'])}}
        if not existing:metadata['parents']=[self._folder(create=True)]
        boundary='spr-state-'+secrets.token_hex(16)
        body=(f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'.encode()+json.dumps(metadata).encode()+
              f'\r\n--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'.encode()+data+f'\r\n--{boundary}--\r\n'.encode())
        url='https://www.googleapis.com/upload/drive/v3/files'+('/'+quote(existing['id'],safe='') if existing else '')
        response=self._upload_multipart(url,existing,boundary,body,progress=progress)
        returned=response.json()
        if not isinstance(returned,dict) or not isinstance(returned.get('id'),str):raise ValueError(tr('云端进度或书签数据无效'))
        result=dict(remote);result.update(saved_page=cleaned['page']+1,page_count=cleaned['page_count'],
                                      state_id=returned['id'],state_modified=returned.get('modifiedTime',''))
        return result

    def download_state(self,item):
        from cloud_state import decode_state
        # Cached state ids may have been invalidated by a newer full PDF upload.
        current=next((book for book in self.books() if book['id']==item.get('id')),None)
        if not current or not current.get('state_id'):return None
        response=self._request('GET','https://www.googleapis.com/drive/v3/files/'+quote(current['state_id'],safe=''),params={'alt':'media'})
        state=decode_state(response.content)
        if state.get('book_id')!=current.get('id') or state.get('base_sha256')!=current.get('sha256'):return None
        return state

    def delete(self,item):
        return self._request('DELETE','https://www.googleapis.com/drive/v3/files/'+quote(item['id'],safe=''))

    def download(self,item):
        return self._request('GET','https://www.googleapis.com/drive/v3/files/'+quote(item['id'],safe=''),params={'alt':'media'}).content

    def logout(self):
        if keyring.get_password(SERVICE,self.provider): keyring.delete_password(SERVICE,self.provider)
        self.tokens = {}

class ProgressBody(__import__('io').BytesIO):
    def __init__(self,data,progress):super().__init__(data);self.total=len(data);self.progress=progress;progress(0,self.total)
    def read(self,size=-1):
        data=super().read(size)
        if data:self.progress(self.tell(),self.total)
        return data
