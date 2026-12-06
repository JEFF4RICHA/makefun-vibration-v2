import os,json,glob,math,statistics as st
from bisect import bisect_left

def med(x): return st.median(x) if x else 0.
def solve(d):
 t=d['timestamps']; v=d['values']; n=len(t)
 def out(s,a=None): return {'label':s,'onset_time':a}
 # near-zero readings represent outages; robust scale ignores sparse low values
 floor=med(v)*.045
 # Separate clearly distinct low/off operating states, based on log-value gaps.
 sv=sorted(v); gaps=[(math.log(sv[i]/sv[i-1]),i) for i in range(1,len(sv)) if sv[i-1]>0 and i>=3 and len(sv)-i>=3]
 if gaps:
  gap,i=max(gaps)
  if gap>math.log(1.5) and med(sv[:i])*3<med(sv[i:]):floor=max(floor,math.sqrt(sv[i]*sv[i-1]))
 p=[(a,math.log(b)) for a,b in zip(t,v) if b>floor and b>0]
 if len(p)<15 or p[-1][0]-p[0][0]<14:return out('insufficient_data')
 # isolated sensor jumps, not persistent shifts
 q=[]
 for i,(a,b) in enumerate(p):
  if 0<i<len(p)-1:
   l,r=p[i-1][1],p[i+1][1]
   if abs(l-r)<.23 and abs(b-(l+r)/2)>.65:continue
  q.append((a,b))
 if len(q)<7:return out('no_change')
 # equal-duration aggregation, robust to bursts of observations
 t0=q[0][0]; end=q[-1][0]; span=end-t0
 width=max(.5,span/160)
 bins={}
 for a,b in q:bins.setdefault(int((a-t0)/width),[]).append((a,b))
 z=[(med([a for a,b in c]),med([b for a,b in c])) for c in bins.values()]
 if len(z)<12:z=q
 if len(z)>220:
  k=math.ceil(len(z)/220);z=[(med([a for a,b in z[i:i+k]]),med([b for a,b in z[i:i+k]])) for i in range(0,len(z),k)]
 x=[a for a,b in z]; y=[b for a,b in z]; m=len(z)
 if m<7:return out('no_change')
 noise=max(.025,med([abs(y[i]-y[i-1]) for i in range(1,m)])*.9)
 base=med(y[:max(5,m//5)])
 # Small changes of operating level are not material baseline changes.
 sy=sorted(y)
 # C: short terminal departure only, using raw effective observation times
 for k in range(2,6):
  if len(q)-k<6:continue
  prev=q[:-k]; tail=q[-k:]; b=med([h for a,h in prev]); jump=med([h for a,h in tail])-b
  raw_times=[a for a,b in p]; ri=bisect_left(raw_times,tail[0][0]); a=(raw_times[ri-1]+raw_times[ri])/2
  if p[-1][0]-a<7 and jump>max(.25,3*noise) and min(h for a,h in tail)>b+max(.13,1.6*noise) and med([h for a,h in prev[-max(5,len(prev)//4):]])<b+max(.13,noise*2):
   if max(h for a,h in prev)<b+jump*.8:return out('insufficient_data')
 if sy[int(.9*(m-1))]-sy[int(.1*(m-1))]<.14:return out('no_change')
 # robust fit of flat/step/ramp/triangle templates on log scale
 def fit(f):
  mf=sum(f)/m; my=sum(y)/m; den=sum((a-mf)**2 for a in f)
  slope=max(0.,sum((a-mf)*(b-my) for a,b in zip(f,y))/max(den,1e-12)); intercept=my-slope*mf
  loss=sum(min(abs(b-intercept-slope*a)**2, 2.5*noise*abs(b-intercept-slope*a)) for a,b in zip(f,y))
  return loss,slope
 null=sum(min((b-med(y))**2,2.5*noise*abs(b-med(y))) for b in y)
 best=(null,'no_change',None,0.)
 rawt=[a for a,b in p]
 for j in range(3,m-4):
  a=(x[j-1]+x[j])/2; idx=bisect_left(rawt,a)
  if idx<6 or len(rawt)-idx<7 or a-rawt[0]<9 or end-a<13:continue
  delta=[max(0,b-a) for b in x]; duration=end-a
  for typ,fs in [('sustained_rise',[[h/duration for h in delta],[(h/duration)**2 for h in delta],[(h/duration)**.6 for h in delta]]),('step_stable',[[min(1,h/w) for h in delta] for w in (max(.01,x[j]-a),max(.2,duration*.09),duration*.22)]),('spike_recovery',[[max(0,min(h/(duration*f),(duration-h)/(duration*(1-f)))) for h in delta] for f in (.25,.45,.65)])]:
   for f in fs:
    loss,amp=fit(f)
    if amp<max(.115,2.0*noise):continue
    loss+=noise**2*(3 if typ!='spike_recovery' else 4)
    if loss<best[0]:best=(loss,typ,a,amp)
 loss,typ,a,amp=best
 # A pulse can recover early and remain at baseline. Search paired raw boundaries
 # around gaps as well as ordinary readings, using robust group medians.
 bestpulse=None
 for j in range(3,m-4):
  a0=(x[j-1]+x[j])/2; idx=bisect_left(rawt,a0)
  if idx<6 or len(rawt)-idx<7 or a0-rawt[0]<10 or end-a0<14:continue
  pre=med(y[:j])
  for k in range(j+3,m-2,max(1,m//55)):
   mid=med(y[j:k]); post=med(y[k:]); amp0=mid-pre
   if amp0<max(.25,3*noise) or post-pre>amp0*.45 or abs(post-pre)>max(.25,amp0*.45):continue
   err=sum(min(abs(b-c)**2,2.5*noise*abs(b-c)) for b,c in zip(y,[pre]*j+[mid]*(k-j)+[post]*(m-k)))+5*noise**2
   if bestpulse is None or err<bestpulse[0]:bestpulse=(err,a0)
 if bestpulse and bestpulse[0]<min(null*.65,loss*.9):return out('spike_recovery',bestpulse[1])
 if typ=='no_change' or loss> null*.85:return out('no_change')
 return out(typ,a)

def main():
 src=os.getenv('MAKEFUN_INPUT_DIR','/input');dst=os.getenv('MAKEFUN_OUTPUT_DIR','/output');os.makedirs(dst,exist_ok=True)
 for f in sorted(glob.glob(os.path.join(src,'*.in'))):
  with open(f,encoding='utf-8') as h:d=json.load(h)
  with open(os.path.join(dst,os.path.basename(f)[:-3]+'.out'),'w',encoding='utf-8') as h:json.dump(solve(d),h,allow_nan=False,separators=(',',':'));h.write('\n')
if __name__=='__main__':main()
