import sys,os; sys.path.insert(0,'.')
import numpy as np, pandas as pd
from app.pipeline import nlp
corpus=pd.read_csv('data/nlp_corpus.csv'); corpus['event_date']=pd.to_datetime(corpus.event_date)
cs=nlp._with_seed(corpus,'data/nlp_corpus.csv')
m=nlp.TextModel().fit(cs.text,cs.label_intent,cs.label_topic,cs.label_competitor_mention.astype(str),cs.ai_sentiment)
w=pd.read_csv(sys.argv[1])
P=m.predict(w.text)
ic=np.array(m.classes('intent')); w['r_intent']=ic[P['intent'].argmax(1)]; w['r_conf']=P['intent'].max(1)
cc=m.classes('comp'); w['r_comp']=P['comp'][:,cc.index('True')]>=.5
w.to_csv(sys.argv[2],index=False,encoding='utf-8'); print('done',len(w))
