"""Recursive, closed public schemas. Synthetic evidence is data, not capabilities."""
import math
STATE_KEYS={'week','jobs','active','cost'}
JOB_REQUIRED={'id','kind','job_type','release','due','work','remaining','start'}
JOB_OPTIONAL={'source_id','time'}
RECORD_KEYS={'week','action','cost','cost_components','arrivals','completions','end_jobs','active','productive_work','busy_hours','pm_exposure','ordinary_count','corrective_count'}

def integer(x,label,lo=0):
 if isinstance(x,bool) or not isinstance(x,int) or x<lo:raise ValueError('Invalid integer: '+label)

def number(x,label,lo=None):
 if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or (lo is not None and x<lo):raise ValueError('Invalid scalar: '+label)

def owner(x):
 if x is not None:integer(x,'active')

def job(j):
 if not isinstance(j,dict) or not JOB_REQUIRED<=set(j) or set(j)-JOB_REQUIRED-JOB_OPTIONAL:raise ValueError('Closed job schema')
 integer(j['id'],'job ID')
 if not isinstance(j['kind'],str) or j['kind'] not in ('pm','repair','corrective'):raise ValueError('Unknown job kind')
 if not isinstance(j['job_type'],str) or j['job_type'] not in ('PM','ordinary','new'):raise ValueError('Job type must be a bounded string')
 for k in ('release','due','work','remaining'):number(j[k],k,0 if k in ('work','remaining') else None)
 if j['work']<=0 or j['remaining']>j['work']+1e-5:raise ValueError('Invalid work state')
 if j['start'] is not None:number(j['start'],'start')
 if 'source_id' in j:integer(j['source_id'],'source ID')
 if 'time' in j:number(j['time'],'completion time')

def state(s):
 if not isinstance(s,dict) or set(s)!=STATE_KEYS:raise ValueError('Closed state schema')
 integer(s['week'],'week');owner(s['active']);number(s['cost'],'cost',0)
 if not isinstance(s['jobs'],list) or len(s['jobs'])>10000:raise ValueError('Job list budget')
 for j in s['jobs']:job(j)
 ids=[j['id'] for j in s['jobs']]
 if len(ids)!=len(set(ids)) or (s['active'] is not None and s['active'] not in ids):raise ValueError('Invalid job identity/ownership')

def record(r):
 if not isinstance(r,dict) or set(r)!=RECORD_KEYS:raise ValueError('Closed record schema')
 for k in ('week','end_jobs','ordinary_count','corrective_count'):integer(r[k],k)
 owner(r['active'])
 a=r['action']
 if not isinstance(a,list) or len(a)!=2:raise ValueError('Action pair')
 for x in a:integer(x,'action')
 if a[0] not in (32,40,48) or a[1] not in (0,2,4):raise ValueError('Action authority')
 for k in ('cost','productive_work','busy_hours','pm_exposure'):number(r[k],k,0)
 c=r['cost_components']
 if not isinstance(c,dict) or set(c)!={'labor','delay','incident'}:raise ValueError('Closed cost components')
 for k,v in c.items():number(v,k,0)
 for key in ('arrivals','completions'):
  if not isinstance(r[key],list) or len(r[key])>10000:raise ValueError('Event list budget')
  for j in r[key]:job(j)
 base=r['week']*168.;end=base+168.
 for j in r['arrivals']:
  if not base-1e-6<=j['release']<=end+1e-6:raise ValueError('Unavailable arrival')
 for j in r['completions']:
  if 'time' not in j or not base-1e-6<=j['time']<=end+1e-6:raise ValueError('Unavailable completion')
