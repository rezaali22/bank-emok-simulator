"""Armature + animasi berbasis 'arah tulang'.

Pose didefinisikan sebagai arah (vektor, ruang armature) tiap tulang, bukan sudut euler,
supaya tidak perlu memikirkan sumbu lokal tiap tulang.
"""
import math

import bpy
from mathutils import Matrix, Vector


def create_armature(name, bones, collection=None):
    """bones: list (nama, head, tail, parent, connected)."""
    arm = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, arm)
    (collection or bpy.context.scene.collection).objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for bname, head, tail, parent, connected in bones:
        b = arm.edit_bones.new(bname)
        b.head, b.tail, b.roll = Vector(head), Vector(tail), 0.0
        if parent:
            b.parent = eb[parent]
            b.use_connect = connected
        eb[bname] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return obj


def bind(mesh_obj, arm_obj):
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj


def _update():
    bpy.context.view_layer.update()


def reset_pose(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    _update()


def aim(arm_obj, bone, direction):
    """Putar tulang (rotasi minimal) agar sumbu Y-nya menunjuk ke `direction` (ruang armature)."""
    pb = arm_obj.pose.bones[bone]
    cur = pb.matrix.copy()
    cur_dir = (cur.to_3x3() @ Vector((0, 1, 0))).normalized()
    q = cur_dir.rotation_difference(Vector(direction).normalized())
    new = (q.to_matrix() @ cur.to_3x3()).to_4x4()
    new.translation = cur.translation
    pb.matrix = new
    _update()


def turn(arm_obj, bone, axis, deg):
    """Putar tulang (beserta anak-anaknya) `deg` derajat mengelilingi `axis` ruang armature, berporos di
    pangkal tulang. Untuk pilinan (twist) yang tidak bisa dibuat `aim` (aim = rotasi minimal, tanpa twist)."""
    if abs(deg) < 1e-6:
        return
    pb = arm_obj.pose.bones[bone]
    cur = pb.matrix.copy()
    new = (Matrix.Rotation(math.radians(deg), 3, Vector(axis)) @ cur.to_3x3()).to_4x4()
    new.translation = cur.translation
    pb.matrix = new
    _update()


def bone_dir(arm_obj, bone):
    """Arah sumbu Y tulang saat ini (ruang armature)."""
    return (arm_obj.pose.bones[bone].matrix.to_3x3() @ Vector((0, 1, 0))).normalized()


def swing(rest_dir, forward_deg, side_deg=0.0):
    """Arah hasil memutar rest_dir ke depan (-Y) sebesar forward_deg, lalu ke samping (+X) side_deg."""
    v = Matrix.Rotation(math.radians(-forward_deg), 3, "X") @ Vector(rest_dir)
    v = Matrix.Rotation(math.radians(side_deg), 3, "Y") @ v
    return v


def rest_dir(arm_obj, bone):
    b = arm_obj.data.bones[bone]
    return (b.tail_local - b.head_local).normalized()


def key_all(arm_obj, frame, location_bones=("hips",)):
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        if pb.name in location_bones:
            pb.keyframe_insert("location", frame=frame)


def build_action(arm_obj, name, keys, pose_fn, fps_frames, location_bones=("hips",)):
    """keys: list (frame, pose_args). pose_fn(arm_obj, **pose_args) mengatur pose.

    Aksi disimpan sebagai NLA track (mute) agar diekspor glTF sebagai animasi terpisah.
    """
    ad = arm_obj.animation_data or arm_obj.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    ad.action = act
    prev = {}
    for frame, args in keys:
        reset_pose(arm_obj)
        pose_fn(arm_obj, **args)
        # q dan -q = rotasi sama; tanpa ini interpolasi antar kunci bisa memutar jauh (lengan tersentak)
        for pb in arm_obj.pose.bones:
            q = pb.rotation_quaternion
            if pb.name in prev and q.dot(prev[pb.name]) < 0.0:
                pb.rotation_quaternion = -q
            prev[pb.name] = pb.rotation_quaternion.copy()
        key_all(arm_obj, frame, location_bones)
    act.frame_range = (keys[0][0], keys[-1][0])
    act.use_frame_range = True
    ad.action = None
    track = ad.nla_tracks.new()
    track.name = name
    track.strips.new(name, int(keys[0][0]), act)
    track.mute = True
    reset_pose(arm_obj)
    return act


def preview_action(arm_obj, act, frame):
    """Pasang aksi sementara untuk render preview."""
    ad = arm_obj.animation_data
    ad.action = act
    if act.slots:
        ad.action_slot = act.slots[0]
    bpy.context.scene.frame_set(frame)
    _update()
