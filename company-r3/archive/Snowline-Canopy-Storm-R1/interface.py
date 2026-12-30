"""Explicit, read-only handoff. No bpy calls, writes, frame handlers or scene mutation."""
import numpy as np
if __package__:
    from .edge_guard import refine
    from .flight import CUTS,Flight,mag
    from .shapes import Component,Settings
else:
    from edge_guard import refine
    from flight import CUTS,Flight,mag
    from shapes import Component,Settings

# Linear colors are starting values only. Shader choice and integration remain downstream.
FINISH={
    'arrival':dict(tint=(.76,.85,.96),roughness=.45,transmission=0.),
    'impact':dict(tint=(.83,.90,.97),roughness=.66,transmission=.06),
    'powder':dict(tint=(.85,.91,1.),roughness=.71,transmission=.02),
    'bead':dict(tint=(.93,.98,1.),roughness=.09,transmission=.94,ior=1.333),
    'trail':dict(tint=(.88,.95,.99),roughness=.17,transmission=.73,ior=1.333)
}
class Cockpit:
    """Instantiate one per shot. All inputs are evaluated transforms, never camera velocities."""
    def __init__(self,shot,left_extra=.25,oblique=1.,right_rate=138.):
        self.component=Component(shot,Settings(left_extra=left_extra,oblique=oblique,right_rate=right_rate))
    def check_surface(self,canopy_rig_vertices,triangle_indices):
        self.checked=False
        g=self.component.storm.glass
        v=np.asarray(canopy_rig_vertices)
        if v.shape!=g.vertices.shape or not np.isfinite(v).all() or mag(v-g.vertices).max()>.00045:
            raise ValueError('not the calibrated exterior in rig space')
        if not np.array_equal(g.faces,triangle_indices):raise ValueError('triangle order or diagonal differs')
        self.checked=True
    def evaluate(self,frame,rig_world,camera_world,*,fps,lens_mm,sensor_mm,aspect,shift=(0.,0.)):
        s=self.component.storm
        if not (s.first<=frame<=s.last):return ()
        if not getattr(self,'checked',False):raise ValueError('verify the canopy first')
        if frame!=int(frame):raise ValueError('one absolute integer frame per call')
        m=np.asarray(rig_world);cam=np.asarray(camera_world)
        expected=np.array([30.,17.8,36.,16/9,0.,0.])
        if not np.allclose([fps,lens_mm,sensor_mm,aspect,*shift],expected,rtol=0,atol=1.e-4):raise ValueError('camera calibration')
        for mat in (m,cam):
            if mat.shape!=(4,4) or not np.isfinite(mat).all() or not np.allclose(mat[3],[0,0,0,1]):raise ValueError('bad transform')
        i=int(frame-s.first);fl=s.flight
        if mag(m[:3,3]-fl.pos[i])>.035 or np.max(abs(m[:3,:3]-fl.R[i]))>.002:
            raise ValueError('different rig')
        eye,Q=fl.camera(frame)
        if mag(cam[:3,3]-m[:3,3]-m[:3,:3]@eye)>.005 or np.max(abs(cam[:3,:3]-m[:3,:3]@Q))>.002:
            raise ValueError('different camera')
        return self.component.sample(int(frame))

def packed(packets):
    """Return separate body-local meshes. No app-specific structures and no screen overlay."""
    for name,material in FINISH.items():
        pieces=[]
        base=0
        for p in packets:
            if p.kind!=name or not len(p.ids):continue
            v,f,a,ids=p.mesh()
            pieces.append((v,f+base,a,ids))
            base+=len(v)
        if pieces:
            v,f,a,ids=map(np.concatenate,zip(*pieces))
            # Remove collapsed tip faces after float32 quantization. Zero-width ends
            # still share the contact root. Keep original order and event lineage.
            if name in ('impact','bead','trail'):
                v,f,a,ids=refine(v,f,a,ids)
            v=v.astype('f')
            u=v[f[:,1]]-v[f[:,0]]
            w=v[f[:,2]]-v[f[:,0]]
            valid=mag(np.cross(u,w))>1e-14
            f=f[valid]
            used,back=np.unique(f.ravel(),return_inverse=True)
            v=v[used];f=back.reshape(-1,3);a=a[used];ids=ids[used]
            yield dict(kind=name,vertices=v,triangles=f.astype('i4'),
                       opacity=a.astype('f'),event_id=ids.astype('i4'),finish=material.copy())
