"""Streaming transport adapter; stores timing metadata, never event contents."""
import time
from studies.model_build.provider import append


class StreamingResponses:
    def __init__(self,client,out):self.client=client;self.out=out
    def create(self,**kwargs):
        began=time.perf_counter();first=None;count=0;status='interrupted'
        types={};terminal=None;reason=None;code=None;error_type=None;error_hint=None
        try:
            with self.client.responses.stream(**kwargs) as stream:
                for event in stream:
                    count+=1
                    if first is None:first=time.perf_counter()-began
                    kind=getattr(event,'type','untyped');types[kind]=types.get(kind,0)+1
                    if kind in ('response.completed','response.incomplete','response.failed'):
                        terminal=event.response;status=terminal.status
                        reason=getattr(getattr(terminal,'incomplete_details',None),'reason',None)
                        code=getattr(getattr(terminal,'error',None),'code',None)
                # The SDK helper requires response.completed even after an
                # explicit incomplete/failed terminal event. Preserve that
                # response instead of converting it into a generic RuntimeError.
                response=terminal if terminal is not None else stream.get_final_response()
                status=response.status
                return response
        except Exception as exc:
            error_type=type(exc).__name__
            if str(exc)=="Didn't receive a `response.completed` event.":error_hint='missing_response_completed'
            raise
        finally:
            append(self.out/'transport.jsonl',{'transport':'stream','first_event_seconds':first,
                   'events':count,'wall_seconds':time.perf_counter()-began,'terminal_status':status,
                   'event_types':types,'incomplete_reason':reason,'response_error_code':code,
                   'exception_type':error_type,'exception_hint':error_hint})


class StreamingClient:
    def __init__(self,client,out):self.responses=StreamingResponses(client,out)
