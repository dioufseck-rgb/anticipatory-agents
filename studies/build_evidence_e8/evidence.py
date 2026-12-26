"""Operating-record boundary. Hidden state never crosses this adapter."""
from copy import deepcopy

ACTIVITY = {'setup':'setup', 'process':'processing', 'inspect':'inspection', 'rework':'repair'}


def context_from_jobs(jobs):
    return {'resources': {'machines':[{'id':'M1'},{'id':'M2'}], 'staff':[{'id':'T1'}]},
            'job_sheets':[{'job':j,'release':p['release'],'due':p['due'],'weight':p['weight'],
                           'estimates':{'setup':p['setup'],'processing':p['process'],
                                        'inspection':p['inspect'],'repair':p['rework']}}
                          for j,p in sorted(jobs.items())]}


def jobs_from_context(context):
    return {p['job']:dict(release=p['release'],due=p['due'],weight=p['weight'],
                         setup=p['estimates']['setup'],process=p['estimates']['processing'],
                         inspect=p['estimates']['inspection'],rework=p['estimates']['repair'])
            for p in context['job_sheets']}


def command_record(at, command, accepted):
    return {'at':at,'kind':'command',**{k:deepcopy(command[k]) for k in ('verb','machine','job') if k in command},
            'status':'accepted' if accepted else 'rejected'}


def observable_changes(before, after):
    """Observed PLC activity and quality records; never scheduled finish times."""
    at=after['now']; records=[]
    for job,p in sorted(after['jobs'].items()):
        if before['now'] < p['release'] <= at:
            records.append({'at':p['release'],'kind':'job_released','job':job})
    for i,(a,b) in enumerate(zip(before['machines'],after['machines'])):
        old,new=a['phase'],b['phase']; mid='M'+str(i+1)
        changed=(old,a['job'])!=(new,b['job'])
        if not changed:continue
        if old in ACTIVITY:
            records.append({'at':at,'kind':'activity_finished','machine':mid,'job':a['job'],
                            'activity':ACTIVITY[old],'staff':['T1'] if old in ('setup','inspect') else []})
        if old=='inspect':
            records.append({'at':at,'kind':'inspection_result','machine':mid,'job':a['job'],
                            'result':'pass' if a['job'] in after['done'] else 'fail'})
        if a['job'] in after['done'] and a['job'] not in before['done']:
            records.append({'at':at,'kind':'job_completed','machine':mid,'job':a['job']})
        if new in ACTIVITY:
            records.append({'at':at,'kind':'activity_started','machine':mid,'job':b['job'],
                            'activity':ACTIVITY[new],'staff':['T1'] if new in ('setup','inspect') else []})
    return records


def native_command(command):
    if set(command)-{'at','verb','machine','job'}:raise ValueError('request not accepted')
    if command.get('machine') not in ('M1','M2'):raise ValueError('request not accepted')
    i=int(command['machine'][1:])-1
    if command.get('verb')=='start' and isinstance(command.get('job'),str):return ['start',i,command['job']]
    if command.get('verb')=='inspect' and 'job' not in command:return ['inspect',i]
    raise ValueError('request not accepted')
