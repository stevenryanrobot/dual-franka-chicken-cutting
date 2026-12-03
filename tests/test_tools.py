import xml.etree.ElementTree as ET
import numpy as np
import pytest
import mujoco as mj
from dualcut.config import Config
from dualcut import scene, tools
from dualcut.tissue import Tissue


# Frozen copy of the first-round (knife_model='box') tool/board builders.
def _legacy_board(cfg,asset,world):
    ET.SubElement(world,'geom',name='board',type='box',size='.24 .23 .025',pos=tools.fmt([cfg.center_x,0,cfg.table_z-.025]),rgba='.55 .39 .23 1',contype='4',conaffinity='31')

def _legacy_tool(cfg,asset,hand,prefix,sensors):
    tool_len=.25 if prefix=='left_' else .35
    offset_y=.18 if prefix=='left_' else 0.
    tool=ET.SubElement(hand,'body',name=prefix+'tool',pos=f'0 {offset_y} {tool_len}',quat='0 1 0 0')
    ET.SubElement(tool,'inertial',mass='.18',pos=f'0 {offset_y/2} {tool_len/2}',diaginertia='.0008 .0008 .0002')
    ET.SubElement(tool,'site',name=prefix+'tcp',pos='0 0 0',size='.003',rgba='0 0 0 0')
    ET.SubElement(tool,'site',name=prefix+'wrist',pos=f'0 {offset_y} {tool_len}',size='.003',rgba='0 0 0 0')
    ET.SubElement(sensors,'force',name=prefix+'force',site=prefix+'wrist')
    ET.SubElement(sensors,'torque',name=prefix+'torque',site=prefix+'wrist')
    shaft_start=.06 if prefix=='right_' else .025
    ET.SubElement(tool,'geom',name=prefix+'shaft',type='capsule',fromto=f'0 0 {shaft_start} 0 {offset_y} {tool_len}',size='.009',rgba='.2 .25 .3 1',contype='1',conaffinity='31',mass='0')
    if prefix=='right_':
        ET.SubElement(tool,'geom',name='knife_blade',type='box',pos='0 0 .025',size=f'{cfg.knife_half_length} .001 .025',rgba='.74 .79 .83 1',contype='8',conaffinity='21',mass='0')
    else:
        ET.SubElement(tool,'geom',name='hold_pad',type='box',pos='0 0 .005',size='.070 .020 .005',rgba='.2 .25 .3 1',contype='16',conaffinity='31',friction='1.3 .01 .001',mass='0')
    return tool

class _Legacy:
    fmt=staticmethod(tools.fmt);add_board=staticmethod(_legacy_board);add_tool=staticmethod(_legacy_tool)


@pytest.mark.parametrize('kw',[{},{'knife_half_length':.06,'center_x':.5,'table_z':.1}])
def test_box_mode_scene_xml_unchanged(kw,monkeypatch):
    cfg=Config(**{'tissue_model':'box','knife_model':'box',**kw});t=Tissue(cfg)
    new=scene.build_scene(cfg,t)
    monkeypatch.setattr(scene,'tools',_Legacy)
    assert scene.build_scene(cfg,t)==new


def test_box_blade_profile_is_legacy_straight_edge():
    p=tools.blade_profile(Config(knife_model='box'))
    assert np.allclose(p['edge'],[[-.085,0],[.085,0]])
    assert p['spine_z']==.05 and p['thickness']==.002 and p['x_min']==-.085 and p['x_max']==.085


@pytest.fixture(scope='module')
def k6():
    cfg=Config(knife_model='knife6',tissue_model='box');t=Tissue(cfg)
    m=mj.MjModel.from_xml_string(scene.build_scene(cfg,t));d=mj.MjData(m)
    mj.mj_forward(m,d);return cfg,m,d


def _in_tcp(m,d,P):
    s=m.site('right_tcp').id
    return (np.asarray(P)-d.site_xpos[s])@d.site_xmat[s].reshape(3,3)


def _mesh_tool(m,d):
    g=m.geom('knife6_visual').id;mid=m.geom_dataid[g]
    a,n=m.mesh_vertadr[mid],m.mesh_vertnum[mid]
    v=m.mesh_vert[a:a+n]@d.geom_xmat[g].reshape(3,3).T+d.geom_xpos[g]
    return _in_tcp(m,d,v)


def test_knife6_compiles_with_contract_names(k6):
    cfg,m,d=k6
    for n in ('right_tool','left_tool'):m.body(n)
    for n in ('right_tcp','right_wrist','left_tcp','left_wrist'):m.site(n)
    for n in ('right_force','right_torque','left_force','left_torque'):m.sensor(n)
    for n in ('knife_blade','hold_pad','board'):m.geom(n)
    # visual knife only displays
    g=m.geom('knife6_visual').id
    assert m.geom_contype[g]==0 and m.geom_conaffinity[g]==0 and m.geom_group[g] in (1,2)
    # collision bits as in round 1
    for n in ('knife_blade','knife_blade_belly','knife_blade_tip'):
        g=m.geom(n).id;assert (m.geom_contype[g],m.geom_conaffinity[g])==(8,21)
        assert .0025<=2*m.geom_size[g][1]<=.003
    g=m.geom('hold_pad').id;assert (m.geom_contype[g],m.geom_conaffinity[g])==(16,31)
    for n in ('knife_handle','bracket_post','bracket_clamp','right_flange_adapter'):
        g=m.geom(n).id;assert (m.geom_contype[g],m.geom_conaffinity[g])==(1,31)
    # tool welded to link7 -> no contacts with hand/link7/link6 (parent filter)
    assert m.body_weldid[m.body('right_tool').id]==m.body_weldid[m.body('right_link7').id]
    assert m.body_weldid[m.body('left_tool').id]==m.body_weldid[m.body('left_link7').id]


def test_knife6_tcp_is_edge_midpoint(k6):
    cfg,m,d=k6
    v=_mesh_tool(m,d);prof=tools.blade_profile(cfg);e=prof['edge']
    blade=v[(np.abs(v[:,1])<.0016)&(v[:,0]>e[0,0]-.0005)]
    # nothing of the knife below the edge line z=0
    assert v[:,2].min()>-3e-4
    # working section: edge within 0.7 mm of z=0 and symmetric about the TCP
    lo,hi=prof['work'];assert abs(lo+hi)<1e-9
    w=blade[(blade[:,0]>lo)&(blade[:,0]<hi)]
    assert w[:,2].min()>-3e-4 and np.min(blade[np.abs(blade[:,0])<.003,2])<5e-4
    # heel is at the start of the working section; tip far ahead (+x)
    assert abs(blade[:,0].min()-e[0,0])<1.5e-3 and abs(lo-e[0,0])<1.5e-3
    assert abs(blade[:,0].max()-prof['x_max'])<1.5e-3 and prof['x_max']>.14
    # blade_profile edge follows the mesh lower envelope (<0.5 mm)
    zi=np.interp(blade[:,0],e[:,0],e[:,1])
    assert np.all(blade[:,2]>=zi-3e-4)                # profile is a lower envelope
    for x,z in e[1:-1]:                               # ... and touches the mesh edge
        near=np.abs(blade[:,0]-x)<.004
        assert np.min(np.abs(blade[near,2]-zi[near]))<5e-4,(x,z)
    # spine height within the mesh, profile spine_z conservative
    assert abs(blade[:,2].max()-prof['spine_z'])<1e-3
    # flange (wrist) behind the TCP on the handle side and above it
    w=_in_tcp(m,d,d.site_xpos[m.site('right_wrist').id])
    assert w[0]<-.02 and w[2]>.12


def test_knife6_collision_boxes_do_not_reach_below_edge(k6):
    cfg,m,d=k6
    for n in ('knife_blade','knife_blade_belly','knife_blade_tip','knife_handle','bracket_clamp'):
        g=m.geom(n).id;R=d.geom_xmat[g].reshape(3,3);s=m.geom_size[g]
        corners=np.array([[a,b,c] for a in (-1,1) for b in (-1,1) for c in (-1,1)])*s
        loc=_in_tcp(m,d,corners@R.T+d.geom_xpos[g])
        assert loc[:,2].min()>-1e-6,n


def test_knife6_tool_mass_reasonable(k6):
    cfg,m,d=k6
    right=m.body_subtreemass[m.body('right_tool').id];left=m.body_subtreemass[m.body('left_tool').id]
    knife=tools.K6_MASS['blade']+tools.K6_MASS['handle']
    assert abs(right-sum(tools.K6_MASS.values()))<1e-6
    assert .18<=knife<=.25 and .3<=right<=.45 and .15<=left<=.35
    # gripper housing removed (flange mount)
    assert m.body_mass[m.body('right_hand').id]<.01


@pytest.mark.integration
def test_knife6_static_sensor_reads_tool_weight():
    from dualcut.simulation import Simulation
    s=Simulation(Config(knife_model='knife6'))
    try:
        assert not s.forbidden_contacts()
        for arm in (s.right,s.left):
            w=s.model.body_subtreemass[arm.body]*9.81
            f=s.sensor_force_world(arm)
            assert np.allclose(f,[0,0,w],atol=.02*w),(arm.prefix,f,w)
        # after bias calibration the contact force is zero at rest
        assert np.linalg.norm(s.contact_force(s.right,False))<.02
    finally:s.close()


@pytest.mark.integration
def test_knife6_known_tcp_force_gives_r_cross_f():
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'diag'))
    from tools_force_check import apply_at
    from dualcut.simulation import Simulation
    s=Simulation(Config(knife_model='knife6'))
    try:
        for F in ([0,0,1.],[0,1.,0]):
            r=apply_at(s,s.right,F)
            assert r['force_err']<.03 and r['torque_err']<.003,r
            s.step_many(.3)
        r=apply_at(s,s.left,[0,0,1.]);assert r['force_err']<.03 and r['torque_err']<.003,r
    finally:s.close()
