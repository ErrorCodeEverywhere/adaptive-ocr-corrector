"""Train on random raster pairs only. No code reads evaluation inputs or labels."""
from pathlib import Path
import time,sys,os
base=Path.cwd()
os.environ.update(OMP_NUM_THREADS='3',MKL_NUM_THREADS='3',OPENBLAS_NUM_THREADS='1',TORCH_HOME=str(base/'tmp'))
import torch as t
from torch import nn
import numpy as np
from PIL import Image
t.set_num_threads(3)
t.manual_seed(13082);rng=np.random.default_rng(13082)
scale=int(sys.argv[1])
assert scale in (2,4)
data=[]
for j in range(40):
 def read(i):
  a=np.array(Image.open(base/f'color/{j}-{i}.png').convert('RGB'),dtype=np.float32)
  if np.median(a[:3])<128:a=255-a
  return np.maximum(0.,np.median(a[:2],axis=(0,1))-a)
 low=read(0)
 r,x,blue=low.transpose(2,0,1)
 features=np.stack([x,2*(r-x),2*(blue-x)])/255
 high=read(1 if scale==2 else 2)
 y=(.25*high[:,:,0]+.5*high[:,:,1]+.25*high[:,:,2])/218
 y=y.clip(0.,1.)
 x=x/218
 # Align low/high baselines per row. Preserve horizontal ClearType offsets.
 for k in range(32):
  a=x[k*12:k*12+12];q=y[k*12*scale:(k+1)*12*scale];w=a.shape[1]
  def move(d):
   z=np.roll(q,d,axis=0)
   if d>0:z[:d,:]=0
   if d<0:z[d:,:]=0
   return z
  def cost(z):return np.square(z.reshape(12,scale,w,scale).mean(axis=(1,3))-a).mean()
  q[:]=min((move(d) for d in range(-scale,scale+1)),key=cost)
 data.append(np.concatenate((features,y.reshape(384,scale,576,scale).transpose(1,3,0,2).reshape(scale*scale,384,576))))
print('pairs',len(data),flush=True)
c=32;layers=[]
for i,(a,b) in enumerate([(3,c),(c,c),(c,c),(c,c),(c,scale*scale)]):
 layers.append(nn.Conv2d(a,b,3,padding=1))
 if i!=4:layers.append(nn.ReLU())
net=nn.Sequential(*layers).to(memory_format=t.channels_last)
opt=t.optim.Adam(net.parameters(),lr=.0015)
start=time.time()
for i in range(1,7001):
 batch=t.from_numpy(np.stack([data[j][:,y:y+18,x:x+36]for j,y,x in rng.integers([0,0,1],[40,366,539],size=(16,3))]))
 inp=batch[:,:3]
 inp=inp*t.empty(16,1,1,1).uniform_(.93,1.08)
 pred=net(inp.contiguous(memory_format=t.channels_last))
 diff=(pred-batch[:,3:])[:,:,3:-3,3:-3]
 loss=(diff.square()+.075*diff.abs()).mean()
 opt.zero_grad(set_to_none=True);loss.backward();opt.step()
 if i in (5000,6400):opt.param_groups[0]['lr']*=.3
 if i==1 or i%1000==0 or i==7000:
  print(i,loss.item(),time.time()-start,flush=True)
  params={}
  for j,l in enumerate(layers[::2]):
   params['w'+str(j)]=l.weight.detach().numpy()
   params['b'+str(j)]=l.bias.detach().numpy()
  np.savez_compressed(base/f'color{scale}-{i}.npz',**params)
