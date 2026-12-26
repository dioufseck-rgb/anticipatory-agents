import json
p=json.load(open('/work/packet.json'))
print(len(p['records']))
open('/work/checked.txt','w').write('packet read')
