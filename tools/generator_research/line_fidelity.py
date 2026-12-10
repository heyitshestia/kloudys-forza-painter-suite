"""Reference-only one-pixel arclength stations; no candidate-dependent alignment."""
import numpy as np


def interpolate(image, xy):
    x=np.clip(xy[...,0],0,image.shape[1]-1)
    y=np.clip(xy[...,1],0,image.shape[0]-1)
    i,j=x.astype(int),y.astype(int)
    fx,fy=(x-i)[...,None],(y-j)[...,None]
    ii=np.minimum(i+1,image.shape[1]-1)
    jj=np.minimum(j+1,image.shape[0]-1)
    return ((1-fx)*(1-fy)*image[j,i]+fx*(1-fy)*image[j,ii]
            +(1-fx)*fy*image[jj,i]+fx*fy*image[jj,ii])


def stations(ref, lines, owner=None):
    fields=[]
    for line in lines:
        p=np.array(line["points"],dtype=float)
        delta=np.diff(p,axis=0)
        lengths=np.linalg.norm(delta,axis=1)
        distance=np.r_[0,np.cumsum(lengths)]
        t=np.arange(.5,distance[-1],1.)
        seg=np.searchsorted(distance[1:],t)
        unit=delta[seg]/lengths[seg,None]
        center=p[seg]+unit*(t-distance[seg])[:,None]
        normal=np.stack((-unit[:,1],unit[:,0]),axis=-1)
        xy=center[:,None,:]+np.arange(-5,6)[None,:,None]*normal[:,None,:]
        source=interpolate(ref,xy)
        bg=(source[:,0]+source[:,-1])/2
        axis=source[:,5]-bg
        energy=np.sum(axis**2,axis=1)
        eligible=energy>=32**2
        if owner is not None:
            scale=np.array(owner.shape[::-1])/np.array(ref.shape[1::-1])
            ix,iy=np.rint(center*scale).astype(int).T
            eligible &= owner[iy,ix]==line["owner"]
        fields.append((line["name"],xy,source,axis,np.maximum(energy,1),eligible))
    return fields


def measure(image,fields):
    result={}
    for name,xy,ref,axis,energy,valid in fields:
        actual=interpolate(image,xy)
        def contrast(profile):
            local_bg=(profile[:,0]+profile[:,-1])/2
            return ((profile-local_bg[:,None,:])*axis[:,None,:]).sum(axis=2)/energy[:,None]
        response=contrast(actual)
        hit=(response[:,5]>=.5) & (np.linalg.norm(actual[:,5]-ref[:,5],axis=1)<=np.maximum(24,.65*np.sqrt(energy)))
        def longest(mask):
            bounds=np.flatnonzero(np.diff(np.r_[False,mask,False].astype(int)))
            return max((bounds[1::2]-bounds[::2]).tolist(),default=0)
        if not valid.any(): raise ValueError(f"{name}: no visible contrast-qualified stations")
        # Width in one-pixel bins across the eleven-pixel normal profile.
        def width(values):
            on=values>=.5
            left=np.logical_and.accumulate(on[:,5::-1],axis=1).sum(1)
            right=np.logical_and.accumulate(on[:,5:],axis=1).sum(1)
            return left+right-on[:,5].astype(int)
        width_error=np.abs(width(response)-width(contrast(ref)))
        result[name]=dict(stations=int(valid.sum()),excluded=int((~valid).sum()),hits=int((valid&hit).sum()),
            longest_hit_px=longest(valid&hit),longest_miss_px=longest(valid&~hit),
            longest_reference_px=longest(valid),width_mae_px=float(width_error[valid].mean()),
            cross_section_rgb_mae=float(np.abs(actual[valid]-ref[valid]).mean()))
    return result
