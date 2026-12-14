"""Soft-focus gradients fitted to low-frequency tone profiles. No RGB templates."""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from color_space import hex_to_srgb, linear_srgb_to_oklab, srgb_to_linear
from flow import balance, gamut_map, noise
from layered import compose

PROFILES = json.loads((Path(__file__).resolve().parents[1]/'assets/diffusion.json').read_text())


LIGHT_FIELDS = json.loads((Path(__file__).resolve().parents[1]/'assets/light-fields.json').read_text())
PROFILES.update(LIGHT_FIELDS)
DEFAULT_PROFILE = "384"


def light_fields(rng, size, ref, warp, canonical):
    """Reconstruct four scalar surfaces, then sample all in the same coordinate frame."""
    w,h = size
    n = ref['size']
    dim = 144
    axis = (np.arange(dim)+.5)/dim
    basis = np.cos(np.pi*axis[:,None]*np.arange(n)[None,:])
    co = np.asarray(ref['cosine'])/ref['scale']
    maps = (basis @ co @ basis.T).astype('f')
    x,y = np.meshgrid(np.linspace(0,1,w,dtype='f'),np.linspace(0,1,h,dtype='f'))
    if not canonical:
        if rng.random() < .5:
            x = 1-x
        if rng.random() < .35:
            y = 1-y
        # Gentle displacement preserves the light paths and open intervals.
        x += x*(1-x)*warp*(rng.uniform(-.38,.38)+.081*noise(rng,size,3))
        y += y*(1-y)*warp*(rng.uniform(-.38,.38)+.081*noise(rng,size,3))
    u,v = [np.clip(a*dim-.5,0,dim-1.001) for a in (x,y)]
    i,j = u.astype('i'),v.astype('i')
    du,dv = u-i.astype('f'),v-j.astype('f')
    top = maps[:,j,i]*(1-du)+maps[:,j,i+1]*du
    bottom = maps[:,j+1,i]*(1-du)+maps[:,j+1,i+1]*du
    l,c,p,q = top*(1-dv)+bottom*dv
    return p,l,c,x,y,q


def light_scores(key,p,q,x,y,l):
    """Distribute flavors by the shape of the light, without importing reference hues."""
    a,b = p-.5,q-.5
    if key == '212':
        return [2.6*a+1.5*b, -2.2*a-b, -1.9*b+1.1*a, 1.6*(x-y)-a]
    if key == '211':
        return [2.6*a+1.3*b, -2.5*a, -2.8*b+.5*a, 1.4*(y-x)-a]
    if key == '191':
        return [2.6*a, -3.1*a-1.7*b, 1.9*b-.9*a, 1.9*(y-x)-a]
    if key == '384':
        return [2.4*a-1.1*b, -2.8*a+1.3*(x-.5), 3.3*b-1.2*x, -2*b-y]
    if key == '421':
        # Separate two feathered banks around the pale central channel.
        pale = (l-.82)*19
        edge = np.exp(-((a+.13)/.23)**2)
        return [4.2*a-1.5*b, 5.6*b-.6*a, -5*b-1.5*a+.5*pale+1.5*edge,
                -2*a+2.8*b+1.5*(x-y)]
    raise ValueError(key)


def choose_profile(colors, requested):
    if requested != 'auto':
        return requested
    ab = colors[:,1:]
    chroma = np.linalg.norm(ab,axis=1)
    if len(ab) == 1:
        return '040' if chroma[0] > .125 else '036'
    cosine = np.dot(ab[0],ab[1])/max(chroma[0]*chroma[1],1e-6)
    if cosine < -.1 or (len(ab) >= 3 and cosine < .3 and chroma[0] > .105):
        return '037'
    if chroma[0] < .085 or (len(ab) >= 3 and chroma[1] < .076):
        return '038'
    return '040' if cosine > .88 and chroma[:2].mean() > .103 else '036'


def fields(rng, size, ref, warp, canonical):
    # Evaluate a total-degree Chebyshev expansion over a modest grid.
    # Smoothly remap the domain; never mirror the color assignments themselves.
    n = ref['order']
    grid = np.linspace(-.956,.956,80)
    x,y = np.meshgrid(grid,grid)
    if not canonical:
        x,y = (x,y) if rng.random() < .65 else (y,x)
        x,y = x*rng.choice([-1,1]),y*rng.choice([-1,1])
        x = x + (1-x*x)*warp*(rng.uniform(-.21,.21)+.065*noise(rng,(80,80),3))
        y = y + (1-y*y)*warp*(rng.uniform(-.19,.19)+.060*noise(rng,(80,80),3))
    basis = np.polynomial.chebyshev.chebvander2d(x,y,[n,n])
    use = np.add.outer(np.arange(n+1),np.arange(n+1)).ravel() <= n
    coeff = np.asarray(ref['coefficients'])
    out = basis[...,use] @ coeff
    def up(a):
        return np.asarray(Image.fromarray(a.astype('f')).resize(size,Image.Resampling.BICUBIC))
    return [up(m) for m in (*out.transpose(2,0,1),x,y)]


def grain_layer(rng, width, height, ref):
    # Correlated paper grain at 1, 2 and 6 pixel scales. The finest layer
    # contributes much less than white noise of the same apparent strength.
    a = ref['luma_std_1px']
    b = ref['luma_std_4px']
    def layer(k):
        a = rng.standard_normal((max(2,height//k),max(2,width//k)),dtype='f')
        return np.asarray(Image.fromarray(a).resize((width,height),Image.Resampling.BICUBIC))
    return (.40*a*layer(1)+.75*a*layer(2)+.58*b*layer(6))/255


def render_diffusion(palette, weights, width, height, seed, intensity, process,
                     grain, requested=DEFAULT_PROFILE):
    rng = np.random.default_rng(seed)
    def tones(role):
        return linear_srgb_to_oklab(srgb_to_linear(np.stack([
            hex_to_srgb(entry['palette'][role]) for entry in palette])))
    colors = tones('body')
    key = choose_profile(colors,requested)
    ref = PROFILES[key]
    w = max(300,width//3)
    size = (w,round(w*height/width))
    canonical = seed == 0
    special = key in LIGHT_FIELDS
    dynamic = key == '384' and not canonical
    if dynamic:
        ref_fields = light_fields(rng,(96,96),ref,1.,True)
        p,l,c,scores,layout = compose(palette,weights,size,seed,process,ref_fields)
    elif special:
        p,l,c,x,y,q = light_fields(rng,size,ref,process['warp_scale'],canonical)
    else:
        p,l,c,x,y = fields(rng,size,ref,process['warp_scale'],canonical)
    p = np.clip(p,-.05,1.05)
    l = np.clip(l,.56,.965) if special else np.clip(l,.65,.94)
    c = np.clip(c,.018,.215)
    # Give the lead one broad continuous region. Secondary notes share the
    # remaining surface, with slower variation towards two different edges.
    if special and not dynamic:
        scores = [score/process['diffusion_scale'] for score in light_scores(key,p,q,x,y,l)[:len(weights)]]
    elif not special:
        k = 2.42/process['diffusion_scale']
        axis = .88*y-.45*x
        scores = [k*(p-.5)]
        for j in range(1,len(weights)):
            side = {1:0.,2:-axis,3:axis}[j]
            scores.append(-k*(p-.5)+1.48*side)
    target = weights.copy()
    for j in np.argsort(-target[1:])+1:
        shift = max(0.,(target[j]-target[0]+.015)*.5)
        target[j] -= shift
        target[0] += shift
    mix = balance(np.stack(scores),target)
    area = mix.mean(axis=(1,2))
    # The fitted profile controls illumination and relative pigment density.
    # Every direction in the chromatic plane still comes from a flavor.
    delta,contrast,gain = {'soft':(.051,.87,.74),'balanced':(0.,1.,1.),
                           'expressive':(-.04,1.12,1.16)}[intensity]
    lab = np.zeros((*p.shape,3),dtype='f')
    length = np.zeros_like(p)
    light = (l-l.mean())*contrast+l.mean()+delta
    # Multiple pale notes otherwise lose all distinction under the same highlight.
    if len(target) > 2 and not special:
        c = .78*c+.22*np.maximum(c,.13)
        light -= .008
    source_c = np.linalg.norm(colors[:,1:],axis=1)
    deep,high = tones('core'),tones('highlight')
    for i,(entry,body) in enumerate(zip(palette,colors)):
        dark = entry['family'] in ('nuts_cocoa','tea_herbal','roasted_woody','spice') and body[0]<.61
        base = float(body[0])
        offset = (.53 if dark else .24)*(base-.72)
        if special:
            # Keep highlights open, including when a dark flavor crosses them.
            offset *= .63 if not dark else .81
        tint = body[1:] + .15*(deep[i,1:]-body[1:])*p[...,None] + .19*(high[i,1:]-body[1:])*(1-p[...,None])
        unit = tint/np.maximum(np.linalg.norm(tint,axis=-1,keepdims=True),1e-6)
        depth = min(1.,source_c[i]/.061)*(.74 if dark else 1.)
        chroma = (.85*c+.15*source_c[i])*depth*gain
        if special:
            chroma *= 1.08 if key in ('421','384') else 1.02
        lab[...,0] += mix[i]*(light+offset)
        lab[...,1:] += (mix[i]*chroma)[...,None]*unit
        length += mix[i]*chroma
    actual = np.linalg.norm(lab[...,1:],axis=-1)
    loss = np.clip(1-actual/np.maximum(length,1e-6),0,1)
    lab[...,1:] *= (1+.82*loss)[...,None]
    lab[...,0] += .051*loss*np.clip(length/.05,0,1)
    lab[...,0] = np.where(lab[...,0]>.91,.91+.076*np.tanh((lab[...,0]-.91)/.076),lab[...,0])
    # A dark secondary note can cancel the lighting gradient. Restore
    # its broad range before gamut mapping while preserving the mean.
    span = np.ptp(np.quantile(lab[::3,::3,0],[.05,.95]))
    if span < .050:
        dark,bright = np.quantile(l,[.05,.95])
        lab[...,0] = lab[...,0].mean() + (l-l.mean())*.062/max(.01,bright-dark)
    rgb = gamut_map(lab)
    # Keep orange-brown blends from turning into a solid clipped yellow.
    sat = np.ptp(rgb[::5,::5],axis=-1)/np.maximum(rgb[::5,::5].max(-1),1e-6)
    if np.median(sat) > .88:
        lab[...,1:] *= .84
        rgb = gamut_map(lab)
    full = np.stack([np.asarray(Image.fromarray(ch).resize((width,height),Image.Resampling.BICUBIC))
                     for ch in rgb.transpose(2,0,1)],-1)
    if grain:
        full += (grain/.024)*grain_layer(rng,width,height,ref)[...,None]
    img = Image.fromarray(np.uint8(np.clip(full,0,1)*255+.5))
    diag = {'gradient_style':'flow','pattern':'diffuse','profile':key,
            'canonical_layout':canonical,'field_area_soft':area.astype(float).round(6).tolist(),
            'target_area':target.astype(float).round(6).tolist(),'visible_size':[width,height],
            'reference_slope_p95':ref['slope95'],'bridge_mean':round(float(loss.mean()),5)}
    if dynamic:
        diag['layout'] = layout
    return img,[],diag
