"""Measure a pair of reference archives. Only aggregate statistics are persisted."""
import argparse
import io
import json
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

from color_space import linear_srgb_to_oklab, srgb_to_linear

QUANTILES = [.05, .25, .5, .75, .95]


def measure(rgb):
    lab = linear_srgb_to_oklab(srgb_to_linear(rgb))
    value = rgb.max(-1)
    sat = (value - rgb.min(-1)) / np.maximum(value, 1e-6)
    dy, dx = np.gradient(lab, axis=(0, 1))
    slope = np.sqrt(np.sum(dx*dx + dy*dy, axis=-1))
    # Relative energy above the 8, 16 and 32 grid frequencies.
    errors = []
    for size in [8, 16, 32]:
        approx = np.stack([np.asarray(Image.fromarray(b).resize((size,size), Image.Resampling.BILINEAR)
                          .resize((120,120), Image.Resampling.BICUBIC)) for b in lab.transpose(2,0,1)], -1)
        errors.append(np.sqrt(np.mean((lab-approx)**2)))
    return {**{k: np.quantile(m, QUANTILES) for k,m in [
        ('lightness',lab[...,0]), ('chroma',np.linalg.norm(lab[...,1:],axis=-1)),
        ('saturation',sat), ('slope',slope)]}, 'residual':errors}


def read_archive(path):
    records = []
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if name.startswith('__MACOSX/') or Path(name).name.startswith('.') or Path(name).suffix.lower() not in ('.png','.webp','.avif','.jpg','.jpeg'):
                continue
            with Image.open(io.BytesIO(archive.read(name))) as image:
                thumb = image.resize((120,120), Image.Resampling.BILINEAR).convert('RGB')
                records.append(measure(np.asarray(thumb, dtype=np.float32)/255))
    if not records:
        raise ValueError(f'No reference images in {path}')
    return records


def summarize(rows):
    return {'count':len(rows), **{k:np.median([r[k] for r in rows],axis=0).astype(float).round(6).tolist() for k in rows[0]}}


def fit(groups):
    rows = sorted(sum(groups, []), key=lambda r:r['saturation'][2])
    n = len(rows)
    if n < 3:
        raise ValueError('Need at least three images')
    return {'resolution':120,'quantiles':QUANTILES, 'archives':[summarize(g) for g in groups],
            'all':summarize(rows), 'intensity':{name:summarize(rows[i*n//3:(i+1)*n//3])
                      for i,name in enumerate(('soft','balanced','expressive'))}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives',nargs='+',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    profile = fit([read_archive(path) for path in args.archives])
    args.output.write_text(json.dumps(profile,indent=2)+'\n',encoding='utf8')
