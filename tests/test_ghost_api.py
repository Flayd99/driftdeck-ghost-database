import os, base64, zlib
import urllib.request as u, urllib.error as e, urllib.parse as p, json, pathlib, hashlib, sys
BASE=os.environ['SUPABASE_URL']
KEY=os.environ['SUPABASE_PUBLISHABLE_KEY']
def request(url, method='GET', body=None, token=None, expected=(200,), public=False):
    headers={} if public else {'apikey':KEY}
    if token: headers['Authorization']='Bearer '+token
    if body is not None:
        headers['Content-Type']='application/json' if isinstance(body,dict) else 'application/octet-stream'
        if isinstance(body,dict): body=json.dumps(body).encode()
    try:
        with u.urlopen(u.Request(url,data=body,headers=headers,method=method),timeout=40) as r: status, data=r.status,r.read()
    except e.HTTPError as ex: status,data=ex.code,ex.read()
    if status not in expected: raise RuntimeError(f'{method} {url.split("?")[0]}: HTTP {status}: {data[:500]!r}')
    return status,data

def main():
    _,raw=request(BASE+'/auth/v1/signup','POST',{},expected=(200,201)); token=json.loads(raw)['access_token']; print('PASS anonymous authentication')
    def api(action, method='GET', body=None, expected=(200,), **params):
        status,raw=request(BASE+'/functions/v1/ghost-api?'+p.urlencode(dict(action=action,**params)),method,body,token,expected)
        return status,json.loads(raw)
    for filename,course,cc,total in [('sg10.dat',26,150,141300),('fg40.dat',56,200,112810)]:
        b=(pathlib.Path(__file__).parent/filename).read_bytes(); digest=hashlib.sha256(b).hexdigest()
        args=dict(track_type='stock',stock_track_id=course)
        status,result=api('upload','POST',b,(201,409),**args)
        if status==201: g=result['ghost']; print('PASS upload',filename)
        else:
            _,raw=request(BASE+'/rest/v1/tracks?'+p.urlencode({'select':'id','track_type':'eq.stock','stock_track_id':f'eq.{course}'}),token=token)
            track=json.loads(raw)[0]['id']; g=None
            for offset in range(0,100001,50):
                _,r=api('leaderboard',track_id=track,cc=cc,offset=offset); rows=r['ghosts']; g=next((x for x in rows if x['ghost_sha256']==digest),None)
                if g or len(rows)<50: break
            if not g: raise RuntimeError('Duplicate exists but approved ghost not found')
            print('PASS existing upload found',filename)
        assert (g['cc'],g['total_ms'],g['source_course_id'],g['ghost_sha256'])==(cc,total,course,digest)
        _,r=api('leaderboard',track_id=g['track_id'],cc=cc); assert all(x['cc']==cc for x in r['ghosts']); assert any(x['id']==g['id'] for x in r['ghosts']); print('PASS metadata and leaderboard')
        _,r=api('leaderboard',track_id=g['track_id'],cc=350-cc); assert all(x['cc']==350-cc for x in r['ghosts']); assert not any(x['id']==g['id'] for x in r['ghosts']); print('PASS opposite class exclusion')
        _,r=api('download',id=g['id']); _,download=request(r['url'],public=True); assert download==b; print('PASS byte-identical download')
        api('upload','POST',b,(409,),**args); print('PASS duplicate rejection')
        corrupt=bytearray(b); corrupt[-1]^=1; api('upload','POST',bytes(corrupt),(400,),**args); print('PASS corrupted file rejection')
    print('ALL TESTS PASSED')
if __name__=='__main__':
    try: main()
    except Exception as ex: print('FAIL:',repr(ex)); sys.exit(1)
