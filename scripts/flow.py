"""Continuous color fields driven by flavor weights and measured reference statistics."""
import math
import numpy as np
from PIL import Image
from color_space import (hex_to_srgb, srgb_to_linear, linear_srgb_to_oklab,
                         oklab_to_linear_srgb, linear_to_srgb)


def standardized(x):
    return (x - x.mean()) / max(float(x.std()), 1e-6)


def noise(rng, size, n):
    values = rng.standard_normal((n,n),dtype=np.float32)
    return standardized(np.asarray(Image.fromarray(values).resize(size,Image.Resampling.BICUBIC)))


def probability(scores):
    exp = np.exp(scores - scores.max(axis=0))
    return exp / exp.sum(axis=0)


def balance(scores, weights):
    # Solve only the per-field intercept on a thumbnail. Curvature stays intact.
    thumb = scores[:,2::5,2::5]
    bias = np.zeros_like(weights)[:,None,None]
    for _ in range(50):
        coverage = probability(thumb+bias).mean(axis=(1,2))
        if np.max(abs(coverage-weights)) < .00025:
            break
        bias += 1.65*np.log(weights/np.maximum(coverage,1e-9))[:,None,None]
    return probability(scores+bias)


def surfaces(rng, size, mode, profile, process):
    """An oblique coordinate frame shared by the pigment and the light."""
    w,h = size
    x,y = np.meshgrid(np.linspace(-.5,.5,w,dtype='f'),np.linspace(-.5,.5,h,dtype='f'))
    angle = rng.uniform(-1.2,1.2) + rng.integers(2)*math.pi
    co,si = math.cos(angle),math.sin(angle)
    u,v = x*co+y*si, y*co-x*si
    v *= rng.choice([-1.,1.])
    r8,r16,r32 = profile['residual']
    warp = process['warp_scale']
    smooth = process['diffusion_scale'] * np.clip(.011/profile['slope'][4],.82,1.22)
    ripple = noise(rng,size,4)*r8 + noise(rng,size,8)*r16 + noise(rng,size,16)*r32
    u += warp*(.035*noise(rng,size,3)+.6*ripple)
    v += warp*(.025*noise(rng,size,3)+.55*ripple)
    bend = rng.uniform(-.25,.25)
    base = v + (.5+abs(bend))*(u+bend)**2 - .115
    veil = noise(rng,size,3)
    if mode == 'bloom':
        # Vary the focus along the edge. The lobes dissolve before reaching it.
        a = .56+u
        b = v+rng.uniform(-.25,.25)+.38*u*u
        theta = np.arctan2(b,a+.16)
        radius = np.hypot(a+.16,b)
        phase = theta*rng.uniform(7,11) + 3.7*radius + .25*veil
        scallop = np.cos(phase)+.36*np.cos(phase*1.83+.9)
        strength = np.exp(-((radius-.65)/.46)**2) * np.clip((a+.04)*3,0,1)
        path = radius-.79-.085*scallop*strength
        light = (.54*scallop*strength + 1.45*np.exp(-((path-.04)/(.13*smooth))**2)
                 - .8*np.exp(-((path+.10)/.15)**2)+.32*veil)
        # Broad translucent lobes with a few narrow, tapering glints.
        fibers = np.cos(phase*2.37+.88*radius+.17*veil) + .43*np.cos(phase*3.98+radius*2)
        glint = np.exp(-((path+.075)/(.047*smooth))**2)
        light += (.20*fibers+.46*glint)*strength*np.clip((a+.04)*1.7,0,1)
        p = b+.095*np.sin(phase*.68)*strength
        q = path
    else:
        p = base-.1*veil
        q = u+.16*np.sin(v*5+u*2) + .04*veil
        light = (.55*veil + np.exp(-((base+.05)/(.18*smooth))**2)
                 -.72*np.exp(-((q-.29)/.24)**2) +.15*noise(rng,size,5))
    return standardized(p),standardized(q),standardized(light),angle


def gamut_map(lab):
    # Preserve hue and lightness for even very bright fruit colors.
    rgb = oklab_to_linear_srgb(lab)
    mask = np.any((rgb<0)|(rgb>1),axis=-1)
    if mask.any():
        bad = lab[mask]
        lo,hi = np.zeros(len(bad),dtype='f'),np.ones(len(bad),dtype='f')
        tmp = bad.copy()
        for _ in range(9):
            mid = (lo+hi)*.5
            tmp[:,1:] = bad[:,1:]*mid[:,None]
            check = oklab_to_linear_srgb(tmp)
            valid = np.all((check>=0)&(check<=1),axis=-1)
            lo = np.where(valid,mid,lo)
            hi = np.where(valid,hi,mid)
        tmp[:,1:] = bad[:,1:]*lo[:,None]
        rgb[mask] = oklab_to_linear_srgb(tmp)
    return linear_to_srgb(np.clip(rgb,0,1))


def render_flow(palette, weights, width, height, seed, profile, pattern, process, grain):
    rng = np.random.default_rng(seed)
    mode = 'drift' if pattern in (None, 'auto') else pattern
    w = max(360,width//2)
    size = (w, round(w*height/width))
    p,q,light,angle = surfaces(rng,size,mode,profile,process)
    turn = rng.uniform(-.55,.55)
    angles = turn + np.arange(len(weights))*2*math.pi/len(weights)
    if len(weights)==4:
        angles = angles[[0,2,1,3]]
    if mode == 'bloom':
        p,q = -q,p
    scores = np.stack([math.cos(t)*p + math.sin(t)*q + .17*noise(rng,size,3) for t in angles])
    sharpness = {'bloom':2.15,'drift':1.65}[mode]/process['diffusion_scale']
    # A cluster of many similar secondary notes must not eclipse the lead.
    weights = weights.copy()
    if len(weights)>1 and weights[1:].max() > weights[0]-.015:
        for j in np.argsort(-weights[1:])+1:
            transfer = max(0.,(weights[j]-weights[0]+.015)*.5)
            weights[j] -= transfer
            weights[0] += transfer
    mix = balance(scores*sharpness,weights)
    areas = mix.mean(axis=(1,2))
    l5,_,lm,_,l95 = profile['lightness']
    c5,_,cm,_,c95 = profile['chroma']
    cast = np.zeros((*p.shape,2),dtype='f')
    tone = np.zeros_like(p)
    energy = np.zeros_like(p)
    natural_sat = 0.
    for i, item in enumerate(palette):
        core,body,high = [linear_srgb_to_oklab(srgb_to_linear(hex_to_srgb(item['palette'][k])))
                          for k in ('core','body','highlight')]
        strength = np.linalg.norm(body[1:])
        source = hex_to_srgb(item['palette']['body'])
        natural_sat += float(weights[i]) * float(np.ptp(source)/max(source.max(),1.e-6))
        # Keep cocoa dark and jasmine near ivory even under the same lighting.
        brown = item['family'] in ('nuts_cocoa','roasted_woody','spice','tea_herbal') and body[0]<.61
        base_l = lm + (.61 if brown else .37)*(body[0]-.69)
        base_c = (.62*cm+.38*strength)*min(1.,strength/.078)*(.82 if brown else 1.)
        local = np.tanh(light*.68 + .22*noise(rng,size,3))
        tint = (body[1:] + np.maximum(-local,0)[...,None]*(core-body)[1:]*.55
                + np.maximum(local,0)[...,None]*(high-body)[1:]*.6)
        tint /= np.maximum(np.linalg.norm(tint,axis=-1,keepdims=True),1e-6)
        c = base_c*(1-.53*local*(c95-c5)/.10) * (.86+.14*weights[i]/weights.max())
        cast += (mix[i]*c)[...,None]*tint
        tone += mix[i]*(base_l+local*(l95-l5)*.63)
        energy += mix[i]*c
    length = np.linalg.norm(cast,axis=-1)
    cancellation = 1-np.clip(length/np.maximum(energy,1e-6),0,1)
    # Bridge opposing hues with transmitted light instead of a brown middle.
    tone += .12*cancellation * np.minimum(energy/.035,1)
    cast *= (1+.65*cancellation)[...,None]
    tone = np.where(tone>.91,.91+.078*np.tanh((tone-.91)/.078),tone)
    lab = np.concatenate([tone[...,None],cast],axis=-1)
    # Estimate actual gamut loss, then rebalance the mids before final mapping.
    target_sat = profile['saturation'][2]*np.clip(.38+1.18*natural_sat,.42,1.08)
    probe = gamut_map(lab[::6,::6])
    median = np.median(np.ptp(probe,axis=-1)/np.maximum(probe.max(-1),1e-6))
    gain = float(np.clip((target_sat/max(.025,median))**.83,.82,1.65))
    lab[...,1:] *= gain
    rgb = gamut_map(lab)
    full = np.stack([np.asarray(Image.fromarray(ch).resize((width,height),Image.Resampling.BICUBIC))
                     for ch in rgb.transpose(2,0,1)],-1)
    full += grain*.42*rng.standard_normal((height,width,1),dtype='f')
    image = Image.fromarray(np.uint8(np.clip(full,0,1)*255+.5))
    diag = {'gradient_style':'flow','pattern':mode,'rotation_deg':round(math.degrees(angle)%360,2),
            'field_area_soft':areas.astype(float).round(6).tolist(),
            'target_area':weights.astype(float).round(6).tolist(),
            'saturation_target':round(float(target_sat),5),'chroma_gain':round(gain,4),
            'visible_size':[width,height],'bridge_mean':round(float(np.mean(cancellation)),5)}
    return image,[],diag


def evaluate_flow(image, diag, profile):
    thumb = np.asarray(image.resize((120,120), Image.Resampling.BILINEAR),dtype='f')/255
    lab = linear_srgb_to_oklab(srgb_to_linear(thumb))
    dy,dx = np.gradient(lab,axis=(0,1))
    slope = np.sqrt(((dx**2+dy**2)).sum(-1))
    sat = 1-thumb.min(-1)/np.maximum(thumb.max(-1),1e-6)
    areas = np.array(diag['field_area_soft'])
    err = float(np.max(abs(areas-np.array(diag['target_area']))))
    diffuse = diag['pattern'] == 'diffuse'
    limit = 3.7*diag['reference_slope_p95'] if diffuse else max(.045,4.5*profile["slope"][4])
    metrics = {'primary_flavor_area':float(areas[0]), 'max_area_error':round(err,5),
               'slope_p95':round(float(np.quantile(slope,.95)),5),
               'median_saturation':round(float(np.median(sat)),5),
               'median_lightness':round(float(np.median(lab[...,0])),5),
               'lightness_span':round(float(np.ptp(np.quantile(lab[...,0],[.05,.95]))),5)}
    rules = {'min_primary_area':.38,'require_largest_primary':True,'max_area_error':.018,'max_slope_p95':limit,'min_lightness_span':.035 if diffuse else .065}
    failures = [name for name,failed in [('area',err>rules['max_area_error'] or areas[0]<rules['min_primary_area'] or areas[0]<areas.max()),
        ('edges',metrics['slope_p95']>limit),('flat',metrics['lightness_span']<rules['min_lightness_span'])] if failed]
    return {'passed':not failures,'rules':rules,'metrics':metrics,'failures':failures}
