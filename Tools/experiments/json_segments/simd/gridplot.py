"""Display independent runs side by side with one common color scale."""
import numpy as np, matplotlib as mpl,matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from gridstats import pairs
mpl.rcParams.update({'svg.fonttype':'none','svg.hashsalt':'grid','font.size':10})
labels={'V':'np_visit','L':'np_emit_leaf','E':'np_emit'}
cm=LinearSegmentedColormap.from_list('time',['#064d68','#51a5bb','#faf7ec','#e9935c','#9b3227'])
fig,axes=plt.subplots(3,3,figsize=(11.1,10.9))
fig.subplots_adjust(left=.115,right=.97,bottom=.115,top=.885,wspace=.23,hspace=.28)
for col,pair in enumerate(pairs):
    data=np.loadtxt('gridprofile.csv',delimiter=',',skiprows=1,usecols=range(3,11))[256*col:256*(col+1)]
    for row,values in enumerate([np.median(data[:,:3],axis=1),np.median(data[:,3:6],axis=1),data[:,-1]]):
        ax=axes[row,col]
        im=ax.imshow(values.reshape(16,16),origin='lower',extent=(-2,62,-2,62),
                     cmap=cm,vmin=-4,vmax=4,interpolation='nearest')
        ax.set(xticks=range(0,61,12),yticks=range(0,61,12))
        ax.tick_params(length=0,pad=4)
        if row==0:ax.set_title(labels[pair[0]]+' × '+labels[pair[1]],weight='bold',pad=9)
        if row==2:ax.set_xlabel(labels[pair[0]])
        ax.set_ylabel(labels[pair[1]])
        for spine in ax.spines.values():spine.set_visible(False)
for y,label in zip([.78,.505,.23],['First pass','Second pass','Residual']):
    fig.text(.022,y,label,rotation=90,weight='bold',ha='center',va='center',fontsize=12)
fig.suptitle('JSON encoding time by function placement',fontsize=18,weight='bold',y=.978)
fig.text(.52,.93,'Each axis shows added 64-byte lines. The third function stays fixed.',ha='center',fontsize=12)
cbar=fig.colorbar(im,cax=fig.add_axes([.26,.049,.52,.015]),orientation='horizontal',extend='both')
cbar.set_label('CPU time change in percentage points    /    blue is faster')
fig.savefig('gridplot.svg',metadata={'Date':None})
fig.savefig('gridplot.png',dpi=120)
