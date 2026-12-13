import sys,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import numpy as np
import train
from grade_forecast.model import load_bundle,score_matrix
data,_,_=train.load_data(root/'datasets/public_kz')
bundle=load_bundle(root/'artifacts')
results=[]
for stage in ('early','late'):
 cols=train.FEATURES[stage]; target='final' if stage=='early' else 'exam'
 old=np.clip(score_matrix(bundle['stages'][stage],data['validation'][cols].to_numpy()),0,100)
 for config in [{'depth':3,'iterations':500,'loss_function':'MAE'},{'depth':4,'iterations':500,'loss_function':'MAE'},{'depth':5,'iterations':500,'loss_function':'MAE'},{'depth':4,'iterations':250,'loss_function':'RMSE'}]:
  m=train.fit_model('catboost',data['train'][cols].to_numpy(),data['train'][target].to_numpy(),config)
  pred=train.predict_scored(m,data['validation'][cols].to_numpy())
  results.append({'stage':stage,'parameters':config,'validation_mae':float(np.abs(pred-data['validation'][target]).mean()),'reference_mae':float(np.abs(old-data['validation'][target]).mean())})
(root/'artifacts/improvement_trials.json').write_text(json.dumps({'selection_data':'validation only','decision':'Retain released models pending independent prospective AIU validation. Existing test has already been inspected.','trials':results},indent=2),encoding='utf8')
print(json.dumps(results,indent=2))
