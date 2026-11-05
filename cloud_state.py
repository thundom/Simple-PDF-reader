"""Validated reading and outline metadata for the personal cloud edition.

The sidecar format contains no PDF body, passwords, annotations, or executable
PDF actions. Applying outlines respects document permissions and remains undoable.
"""
import json
import math
import re
import hashlib
from io import BytesIO
from pypdf import PdfReader,PdfWriter
from bookmarks import outline_entries
from i18n import tr

MAX_STATE_BYTES=1024*1024
MAX_BOOKMARKS=10000
MAX_DEPTH=32
MAX_TITLE=1000
VIEWS={'单页','双页','连续滚动','双页连续'}

def invalid():return ValueError(tr('云端进度或书签数据无效'))

def validate_state(state,page_count=None):
    if not isinstance(state,dict) or type(state.get('version')) is not int or state.get('version')!=1:raise invalid()
    count=state.get('page_count');page=state.get('page')
    if type(count) is not int or not 1<=count<=100000 or type(page) is not int or not 0<=page<count:raise invalid()
    if page_count is not None and count!=page_count:raise ValueError(tr('页面数量已改变，请先同步完整 PDF'))
    values={}
    for key,minimum,maximum in (('zoom',.1,5),('offset',0,1)):
        value=state.get(key,0 if key=='offset' else 1)
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not minimum<=value<=maximum:raise invalid()
        values[key]=float(value)
    view=state.get('view','单页')
    if not isinstance(view,str) or view not in VIEWS:raise invalid()
    seen=0
    def nodes(items,depth=1):
        nonlocal seen
        if not isinstance(items,list) or depth>MAX_DEPTH:raise invalid()
        result=[]
        for item in items:
            seen+=1
            if seen>MAX_BOOKMARKS or not isinstance(item,dict):raise invalid()
            title=item.get('title');target=item.get('page')
            if not isinstance(title,str) or not title.strip() or len(title)>MAX_TITLE or '\x00' in title:raise invalid()
            if target is not None and (type(target) is not int or not 0<=target<count):raise invalid()
            children=item.get('children',[])
            # An empty leaf does not consume another level of the depth budget.
            if not isinstance(children,list):raise invalid()
            result.append({'title':title,'page':target,'children':nodes(children,depth+1) if children else []})
        return result
    if 'bookmarks' not in state:raise invalid()
    cleaned={'version':1,'page':page,'page_count':count,'zoom':values['zoom'],'view':view,'offset':values['offset'],
             'bookmarks':nodes(state['bookmarks'])}
    if 'base_sha256' in state:
        sha=state['base_sha256']
        if not isinstance(sha,str) or not re.fullmatch('[0-9a-fA-F]{64}',sha):raise invalid()
        cleaned['base_sha256']=sha.lower()
    if 'book_id' in state:
        identity=state['book_id']
        if not isinstance(identity,str) or not identity.strip() or len(identity)>256:raise invalid()
        cleaned['book_id']=identity
    try:encoded=json.dumps(cleaned,ensure_ascii=False,allow_nan=False).encode('utf-8')
    except (TypeError,ValueError,UnicodeError,RecursionError):raise invalid()
    if len(encoded)>MAX_STATE_BYTES:raise ValueError(tr('书签同步超过大小限制'))
    return cleaned

def outline_state(document):
    result=[];by_key={}
    for entry in outline_entries(document):
        node={'title':entry['title'],'page':entry['page'],'children':[]};by_key[entry['key']]=node
        parent=by_key.get(entry['parent'])
        (parent['children'] if parent is not None else result).append(node)
    return result

def capture_state(document,page,zoom,view,offset=0):
    return validate_state({'version':1,'page':page,'page_count':len(document),'zoom':zoom,'view':view,
                           'offset':offset,'bookmarks':outline_state(document)})

def content_fingerprint(document):
    """Fingerprint PDF content while excluding only its outline tree.

    Remove the outline before cloning so newly allocated bookmark objects do
    not affect PDF object numbering. No password or encryption key is stored.
    """
    reader=PdfReader(BytesIO(document.data()))
    reader.trailer['/Root'].pop('/Outlines',None)
    writer=PdfWriter(clone_from=reader)
    writer.compress_identical_objects(remove_unreferenced=True)
    output=BytesIO();writer.write(output)
    return hashlib.sha256(output.getvalue()).hexdigest()

def encode_state(state):
    return json.dumps(validate_state(state),ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')

def decode_state(data):
    if not isinstance(data,(bytes,bytearray)) or len(data)>MAX_STATE_BYTES:raise invalid()
    try:state=json.loads(data.decode('utf-8'))
    except (ValueError,UnicodeError,RecursionError):raise invalid()
    return validate_state(state)

def apply_state(document,state):
    cleaned=validate_state(state,page_count=len(document))
    if outline_state(document)!=cleaned['bookmarks']:
        document.ensure_allowed('modify')
        document.checkpoint();document.writer._root_object.pop('/Outlines',None)
        def add(nodes,parent=None):
            for node in nodes:
                reference=document.writer.add_outline_item(node['title'],node['page'],parent=parent)
                add(node['children'],reference)
        add(cleaned['bookmarks'])
    return {key:cleaned[key] for key in ('page','zoom','view','offset')}
