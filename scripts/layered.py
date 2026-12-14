"""Generate free layouts with the tone and soft transitions of profile 384."""
from hashlib import blake2s
import math
import numpy as np
from flow import noise, standardized

# Each category can move between several forms. All variation is continuous.
FORMS = ('fan', 'pool', 'arc', 'current', 'horizon', 'overlap')
PREFERENCES = {
    'floral':        (44,  6, 11, 18,  3, 18),
    'berry':         ( 7, 43,  8, 11,  6, 25),
    'citrus':        (14,  5, 48, 19,  4, 10),
    'tropical':      (20,  8, 26, 16,  5, 25),
    'stone_fruit':   (12, 20, 15, 16,  9, 28),
    'tea_herbal':    (15,  5, 12, 39, 21,  8),
    'chocolate_nut': ( 2, 16,  4, 15, 47, 16),
    'fermented_winey':(7, 32,  9, 20, 10, 22),
}


def transfer(field, reference):
    """Retain a reference distribution without inheriting pixel positions."""
    levels = [.005,.04,.12,.25,.40,.55,.70,.85,.96,.995]
    a = np.quantile(field[::3,::3],levels)
    b = np.quantile(reference,levels)
    # Mix the percentile fit with a linear slope to avoid flat tails.
    linear = (field-a[4])*(b[7]-b[2])/max(a[7]-a[2],1e-6)+b[4]
    return .80*np.interp(field,a,b).astype('f')+.20*linear


def coordinates(rng, size, mode, warp):
    w,h = size
    x,y = np.meshgrid(np.linspace(-.5,.5,w,dtype='f'),np.linspace(-.5,.5,h,dtype='f'))
    angle = rng.uniform(-math.pi,math.pi)
    if mode == 'horizon':
        angle = rng.uniform(-.4,.4)
    co,si = math.cos(angle),math.sin(angle)
    u,v = x*co+y*si, y*co-x*si
    strength = rng.uniform(.019,.046)*warp
    for field in (u,v):
        field += strength*(noise(rng,size,3)+.24*noise(rng,size,5))
    u -= rng.uniform(-.16,.16)
    v -= rng.uniform(-.17,.17)
    bend = rng.uniform(.6,1.22)
    if mode == 'fan':
        # Open a soft fan from an off-frame origin.
        span = np.maximum(.12,.64+u)
        slope = np.arctan2(v,span+.12)
        a = .64*u+.37*np.cos(slope*rng.uniform(3.2,5.3)+u*bend)*np.sqrt(span)
        b = v-.48*u*u + .095*np.sin(3*slope)
    elif mode == 'pool':
        # An asymmetric group of overlapping washes with no fixed center.
        a = np.exp(-((u+.17)**2/.19+(v-.08)**2/.095))
        a += .74*np.exp(-((u-.18)**2/.082+(v+.17)**2/.13))
        b = u+v*bend+.13*np.sin(6*u)
    elif mode == 'arc':
        radius = np.hypot(u+.47,(v-.21)*bend)
        a = np.exp(-((radius-rng.uniform(.39,.68))/.26)**2)+.34*v
        b = v+.24*u-.19*radius
    elif mode == 'current':
        a = v+.23*np.sin(5*u*bend+rng.uniform(-2,2))+.14*u
        b = u-.14*np.cos(5*v+2*u)
    elif mode == 'horizon':
        a = -v + .10*np.cos(4*u*bend+.7)
        b = u+.12*np.sin(5*v+u)
    else:
        a = u+.18*np.cos(5*v+2*u)+.14*np.sin(4*u)
        b = v-.22*np.sin(4*u*bend+v)
    return standardized(a),standardized(b),angle


def compose(palette, weights, size, seed, process, reference):
    # Resolved color/category pairs keep translated cards in register.
    identity = '|'.join(f"{p['category']}:{p['palette']['body']}:{w:.6f}"
                        for p,w in zip(palette,weights))
    salt = int.from_bytes(blake2s(identity.encode(),digest_size=4).digest(),'little')
    rng = np.random.default_rng([int(seed),salt])
    prefs = np.asarray([PREFERENCES.get(p['category'],(1,)*6) for p in palette],float)
    prefs /= prefs.sum(axis=1,keepdims=True)
    chances = .68*prefs[0] + .32*np.average(prefs,axis=0,weights=weights)
    mode = str(rng.choice(FORMS,p=chances))
    a,b,angle = coordinates(rng,size,mode,process['warp_scale'])
    # The 384 reference supplies only tone statistics, never a layout mask.
    p0,l0,c0,_,_,_ = reference
    mist = noise(rng,size,3)
    fine = noise(rng,size,5)
    direction = rng.choice([-1,1])
    b *= direction
    primary = a+.18*mist+.12*fine
    crossing = b-.22*a+.20*noise(rng,size,3)
    light_axis = rng.uniform(-1.22,1.22)
    if mode == 'horizon':
        light_axis *= .56
    light = math.cos(light_axis)*a+math.sin(light_axis)*b+.34*mist+.12*fine
    # Displace the wash away from the lightest part of the paper.
    light += .27*np.exp(-((a+.4*b-.36)/.48)**2)
    density = -.85*light-.32*primary+.24*noise(rng,size,3)
    p = transfer(primary,p0)
    l = transfer(light,l0)
    c = transfer(density,c0)
    # Let the second and third notes trade positions and reach across the
    # primary field. Keep the main weight independent of the light source.
    turn = rng.uniform(.35,1.23)
    if mode == 'pool':
        turn *= .60
    second = -math.cos(turn)*primary+math.sin(turn)*crossing
    third = -math.sin(turn)*primary-math.cos(turn)*crossing
    fourth = .38*primary-.25*crossing+.8*noise(rng,size,3)
    axes = (primary,second,third,fourth)
    scale = rng.uniform(1.03,1.25)/process['diffusion_scale']
    scores = []
    for i,entry in enumerate(palette):
        softness = {'floral':.88,'tea_herbal':.92,'berry':1.10,'citrus':1.06}.get(entry['category'],1.)
        axis = standardized(axes[i]+.16*noise(rng,size,3))
        if i:
            # Broad shoulders keep weaker notes visible beyond the corners.
            axis = standardized(np.tanh(axis*.87))
        scores.append(axis*scale*softness*(1+.10*i))
    details = {'form':mode,'direction_degrees':round(math.degrees(angle),2),
               'light_axis_degrees':round(math.degrees(light_axis),2),
               'lead_category':palette[0]['category'],'flavor_key':f'{salt:08x}'}
    return p,l,c,scores,details
