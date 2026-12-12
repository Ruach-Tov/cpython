import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl
mpl.rcParams.update({'svg.fonttype':'none','svg.hashsalt':'line','font.size':10})
x=np.arange(64)
a,b=[np.loadtxt(f,delimiter=',',skiprows=1)[:,-1].reshape(-1,64) for f in ['lineprofile.csv','linevalidation.csv']]
fig,ax=plt.subplots(figsize=(9,4.6))
fig.subplots_adjust(left=.105,right=.96,bottom=.19,top=.79)
for y,c,label in [(a,'#465bad','Initial sweep (2 pages)'),(b,'#007665','Fresh sweep (4 pages)')]:
    med=np.median(y.reshape(-1,16,4),axis=(0,2))
    ax.plot(x[::4]+1.5,med,'o-',color=c,label=label,lw=2,ms=5)
ax.axhline(0,color='#939faa',lw=.9)
ax.set(xlim=(0,64),xticks=range(0,65,8),xlabel='Displacement in 64-byte lines, modulo 64',ylabel='CPU time relative to round median (%)')
ax.spines[['top','right','left']].set_visible(False)
ax.grid(axis='y',alpha=.23)
ax.legend(loc='lower center',bbox_to_anchor=(.5,1),ncol=2,frameon=False)
fig.suptitle('JSON encoding time by position within a 4 KiB page',y=.97,fontsize=15,weight='bold')
fig.text(.51,.025,'256 records with empty fields   /   Median across groups of four adjacent offsets and all pages',ha='center',color='#425468')
fig.savefig('lineplot.svg',metadata={'Date':None})
