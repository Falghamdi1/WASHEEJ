import sys; sys.path.insert(0,'.')
import pandas as pd, json
from washeej.team.arabic import classify
b=pd.read_csv(sys.argv[1])
rows=[classify(t) for t in b.text]
b['w_intent']=[r['intent'] for r in rows]; b['w_obr']=[r['other_bank_reference'] for r in rows]
b[['text','label_intent','label_competitor_mention','w_intent','w_obr']].to_csv(sys.argv[2],index=False)
print('done',len(b))
