"""Streaming transport adapter; stores timing metadata, never event contents."""
import time
from studies.model_build.provider import append


class StreamingResponses:
    def __init__(self,client,out):self.client=client;self.out=out
    def create(self,**kwargs):
        began=time.perf_counter();first=None;count=0;status='interrupted'
        try:
            with self.client.responses.stream(**kwargs) as stream:
                for event in stream:
                    count+=1
                    if first is None:first=time.perf_counter()-began
                response=stream.get_final_response()
                status=response.status
                return response
        finally:
            append(self.out/'transport.jsonl',{'transport':'stream','first_event_seconds':first,
                   'events':count,'wall_seconds':time.perf_counter()-began,'terminal_status':status})


class StreamingClient:
    def __init__(self,client,out):self.responses=StreamingResponses(client,out)
