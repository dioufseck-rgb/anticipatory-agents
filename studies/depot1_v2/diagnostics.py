"""Offline attribution: adaptive choices restricted to zero deferral."""
from pathlib import Path
import json
from .worlds import Adaptive,initial,legal_actions,step,settings,policy_distribution
class NoDeferral(Adaptive):
    def _value(self,q,s):
        if q==4:return 0.
        best=(float('inf'),None)
        for a in legal_actions(self.config,s):
            if a[1]!=0:continue
            total=0.
            for z,p in self.law:
                nxt,cost,_=step(self.config,q,s,a,z);total+=p*(cost+self.value(q+1,nxt))
            if total<best[0]-1e-8:best=(total,a)
        self.actions[(q,s)]=best[1];return best[0]
def main(directory="results/depot1-v2/offline-001"):
    result={}
    for name,c in settings().items():
        allchoices=Adaptive(c);restricted=NoDeferral(c)
        a=allchoices.value(0,initial(c));b=restricted.value(0,initial(c));check=policy_distribution(c,restricted.choose)['mean']
        assert abs(b-check)<1e-8
        result[name]={'full_adaptive':a,'adaptive_zero_deferral_only':b,'incremental_value_of_deferral_choice':b-a,'forward_check_error':abs(b-check),'scope':'Post-result diagnostic; only action set restricted, scenario parameters unchanged.'}
    (Path(directory)/'deferral_attribution.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
