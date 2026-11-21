import pandas as pd, numpy as np
W2G={'external_offer':'OFFER_EXIT','exit_signal':'OFFER_EXIT','price_negotiation':'PRICE','service_failure':'SERVICE','complaint':'SERVICE','management_change':'GOV','distress':'DISTRESS','seasonal_explanation':'SEASONAL','expansion_positive':'POS','inquiry':'NEUTRAL','statement_request':'NEUTRAL'}
R2G={'عرض منافس':'OFFER_EXIT','تحضير للخروج':'OFFER_EXIT','ضغط سعري':'PRICE','فشل خدمة':'SERVICE','شكوى بسيطة':'SERVICE','تغيير حوكمة':'GOV','تقليص صلاحيات':'GOV','ضائقة مالية':'DISTRESS','تفسير موسمي':'SEASONAL','توقف مؤقت':'SEASONAL','رضا':'POS','فرصة توسع':'POS','احتفاظ':'POS','روتيني':'NEUTRAL','ذكر منافس بلا نية':'NEUTRAL'}  # انقطاع تواصل has no WASHEEJ equivalent: excluded
RISK={'OFFER_EXIT','PRICE','SERVICE','GOV'}
def rep(name,y,p,ycomp,pcomp):
    y=np.array(y);p=np.array(p);acc=(y==p).mean()
    yr=np.isin(y,list(RISK));pr=np.isin(p,list(RISK))
    rec=(yr&pr).sum()/max(yr.sum(),1); fpr=(~yr&pr).sum()/max((~yr).sum(),1)
    yc=np.array(ycomp,bool);pc=np.array(pcomp,bool)
    cp=(yc&pc).sum()/max(pc.sum(),1);cr=(yc&pc).sum()/max(yc.sum(),1)
    print(f"{name:46s} n={len(y):3d} coarse-intent acc {acc:.2f} | risk recall {rec:.2f} false-risk rate {fpr:.2f} | competitor-mention P {cp:.2f} R {cr:.2f}")
a=pd.read_csv('nlp_w_on_radar.csv'); a=a[a.label_intent.isin(R2G)]
rep('WASHEEJ rules on Radar realistic set (128, minus 8 no-contact)',a.label_intent.map(R2G),a.w_intent.map(W2G),a.label_competitor_mention,a.w_obr)
b=pd.read_csv('nlp_r_on_w.csv')
rep('Radar TF-IDF on WASHEEJ validation set (48)',b.intent.map(W2G),b.r_intent.map(R2G).fillna('OTHER'),b.other_bank_reference,b.r_comp)
# Radar's own low-confidence rate
print('Radar conf<0.5 on WASHEEJ set:',(b.r_conf<.5).mean().round(2),' median conf',b.r_conf.median().round(2))
# errors on WASHEEJ's hard cases
b['ok']=b.intent.map(W2G)==b.r_intent.map(R2G).fillna('OTHER')
hard=b[b.group.isin(['ambiguous','competitor_reference','mixed_language'])]
print('Radar on WASHEEJ hard groups:',hard.groupby('group').ok.mean().round(2).to_dict())
c=b[(b.other_bank_reference==False)&(b.r_comp==True)]
print('Radar false competitor flags on WASHEEJ set:',len(c)); print(c[['text','r_intent']].head(6).to_string())
d=a[(a.label_competitor_mention==False)&(a.w_obr==True)]
print('WASHEEJ false other-bank flags on Radar set:',len(d))
