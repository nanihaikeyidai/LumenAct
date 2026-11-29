import * as THREE from "three";

const mapping = {
  rightShoulder: "R_Clavicle", rightUpperArm: "R_Upperarm",
  rightLowerArm: "R_Forearm", rightHand: "R_Hand",
};
// Tripo's props are part of the skinned mesh. Limit joint excursions for this
// rig until the wrist and prop can be checked against the face and book.
const maxAngle = {rightShoulder: .20, rightUpperArm: .48, rightLowerArm: .55, rightHand: .45};

export async function loadHastArm(bones) {
  const response = await fetch("./hast-arm.local.json");
  if (!response.ok) throw new Error("请先运行 prepare_hast_arm.py 准备动作资源");
  const {rate, clips} = await response.json();
  const joints = Object.fromEntries(Object.entries(mapping).map(([name, target]) => {
    const bone = bones.get(target);
    if (!bone) throw new Error("讲师缺少骨骼 " + target);
    return [name, {bone, rest: bone.quaternion.clone(), toLocal: bone.getWorldQuaternion(new THREE.Quaternion()).invert()}];
  }));
  const a = new THREE.Quaternion(), b = new THREE.Quaternion(), neutral = new THREE.Quaternion();
  const clamp = THREE.MathUtils.clamp;
  const smooth = n => { const t = clamp(n, 0, 1); return t * t * (3 - 2 * t); };
  function sample(action, time) {
    for (const joint of Object.values(joints)) joint.bone.quaternion.copy(joint.rest);
    const clip = clips[action];
    if (!clip || time < 0) return;
    const duration = (clip.frames.length - 1) / rate;
    const f = clamp(time * rate, 0, clip.frames.length - 1);
    const i = Math.floor(f), j = Math.min(i + 1, clip.frames.length - 1);
    const weight = .85 * smooth(time / .45) * (1 - smooth((time - duration) / .6));
    for (const [k, name] of clip.joints.entries()) {
      const {bone, rest, toLocal} = joints[name];
      a.fromArray(clip.frames[i][k]).normalize().slerp(b.fromArray(clip.frames[j][k]).normalize(), f - i);
      b.fromArray(clip.frames[0][k]).normalize().invert();
      a.multiply(b);
      // Align the canonical avatar space to the Tripo bone's rest axes.
      a.premultiply(toLocal).multiply(b.copy(toLocal).invert());
      const angle = a.angleTo(neutral);
      const limitedWeight = angle > maxAngle[name] ? weight * maxAngle[name] / angle : weight;
      bone.quaternion.copy(rest).multiply(neutral.slerp(a, limitedWeight));
      neutral.identity();
    }
  }
  return {sample, duration: name => (clips[name].frames.length - 1) / rate + .65};
}
