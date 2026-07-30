import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import type { PoseData, Landmark } from '../types'

const BONES: Array<[string, string]> = [
  ['left_shoulder', 'right_shoulder'],
  ['left_shoulder', 'left_elbow'],
  ['left_elbow', 'left_wrist'],
  ['right_shoulder', 'right_elbow'],
  ['right_elbow', 'right_wrist'],
  ['left_shoulder', 'left_hip'],
  ['right_shoulder', 'right_hip'],
  ['left_hip', 'right_hip'],
  ['left_hip', 'left_knee'],
  ['left_knee', 'left_ankle'],
  ['right_hip', 'right_knee'],
  ['right_knee', 'right_ankle'],
  ['left_shoulder', 'nose'],
  ['right_shoulder', 'nose'],
]

function toVec(lm: Landmark): THREE.Vector3 {
  // MediaPipe: x right, y down, z toward camera → Three.js y up
  return new THREE.Vector3((lm.x - 0.5) * 2.2, -(lm.y - 0.5) * 2.6, -lm.z * 1.4)
}

type Props = {
  pose: PoseData | null
  playing: boolean
  photoUrl?: string | null
}

export function AvatarViewer({ pose, playing, photoUrl }: Props) {
  const mountRef = useRef<HTMLDivElement>(null)
  const poseRef = useRef(pose)
  const playingRef = useRef(playing)
  const photoRef = useRef(photoUrl)

  useEffect(() => {
    poseRef.current = pose
  }, [pose])
  useEffect(() => {
    playingRef.current = playing
  }, [playing])
  useEffect(() => {
    photoRef.current = photoUrl
  }, [photoUrl])

  useEffect(() => {
    const mount = mountRef.current
    if (!mount) return

    const scene = new THREE.Scene()
    scene.background = new THREE.Color('#0f1419')
    scene.fog = new THREE.Fog('#0f1419', 6, 14)

    const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100)
    camera.position.set(0, 0.6, 4.2)

    const renderer = new THREE.WebGLRenderer({ antialias: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    mount.appendChild(renderer.domElement)

    const hemi = new THREE.HemisphereLight('#dce9ff', '#1a1f24', 1.1)
    scene.add(hemi)
    const key = new THREE.DirectionalLight('#ffffff', 1.2)
    key.position.set(2, 4, 3)
    scene.add(key)

    const ground = new THREE.Mesh(
      new THREE.CircleGeometry(3.2, 64),
      new THREE.MeshStandardMaterial({ color: '#1c242c', roughness: 0.9, metalness: 0.05 }),
    )
    ground.rotation.x = -Math.PI / 2
    ground.position.y = -1.35
    scene.add(ground)

    const jointMat = new THREE.MeshStandardMaterial({ color: '#7dd3c0', roughness: 0.35 })
    const boneMat = new THREE.MeshStandardMaterial({ color: '#f0d9a8', roughness: 0.45 })
    const joints = new THREE.Group()
    const bones = new THREE.Group()
    scene.add(joints)
    scene.add(bones)

    const jointMeshes = new Map<string, THREE.Mesh>()
    const ensureJoint = (name: string) => {
      let m = jointMeshes.get(name)
      if (!m) {
        m = new THREE.Mesh(new THREE.SphereGeometry(0.045, 16, 16), jointMat)
        jointMeshes.set(name, m)
        joints.add(m)
      }
      return m
    }

    const boneMeshes: THREE.Mesh[] = BONES.map(() => {
      const mesh = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 1, 8), boneMat)
      bones.add(mesh)
      return mesh
    })

    // Optional photo billboard behind avatar (一期形象预览)
    const textureLoader = new THREE.TextureLoader()
    let photoMesh: THREE.Mesh | null = null

    const setPhoto = (url?: string | null) => {
      if (photoMesh) {
        scene.remove(photoMesh)
        photoMesh.geometry.dispose()
        ;(photoMesh.material as THREE.Material).dispose()
        photoMesh = null
      }
      if (!url) return
      textureLoader.load(url, (tex) => {
        tex.colorSpace = THREE.SRGBColorSpace
        const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, opacity: 0.35 })
        photoMesh = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 1.8), mat)
        photoMesh.position.set(-2.1, 0.2, -0.8)
        scene.add(photoMesh)
      })
    }
    setPhoto(photoRef.current)

    let frameIdx = 0
    let acc = 0

    const applyPose = (landmarks: Landmark[]) => {
      const map = new Map(landmarks.map((l) => [l.name, l]))
      for (const lm of landmarks) {
        const mesh = ensureJoint(lm.name)
        mesh.position.copy(toVec(lm))
        mesh.visible = true
      }
      for (const [name, mesh] of jointMeshes) {
        if (!map.has(name)) mesh.visible = false
      }
      BONES.forEach(([a, b], i) => {
        const mesh = boneMeshes[i]
        const pa = map.get(a)
        const pb = map.get(b)
        if (!pa || !pb) {
          mesh.visible = false
          return
        }
        mesh.visible = true
        const va = toVec(pa)
        const vb = toVec(pb)
        const dir = new THREE.Vector3().subVectors(vb, va)
        const len = dir.length()
        mesh.position.copy(va).add(vb).multiplyScalar(0.5)
        mesh.scale.set(1, len, 1)
        mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().normalize())
      })
    }

    // idle T-pose-ish
    applyPose([
      { name: 'nose', x: 0.5, y: 0.18, z: 0 },
      { name: 'left_shoulder', x: 0.4, y: 0.32, z: 0 },
      { name: 'right_shoulder', x: 0.6, y: 0.32, z: 0 },
      { name: 'left_elbow', x: 0.28, y: 0.32, z: 0 },
      { name: 'right_elbow', x: 0.72, y: 0.32, z: 0 },
      { name: 'left_wrist', x: 0.16, y: 0.32, z: 0 },
      { name: 'right_wrist', x: 0.84, y: 0.32, z: 0 },
      { name: 'left_hip', x: 0.45, y: 0.55, z: 0 },
      { name: 'right_hip', x: 0.55, y: 0.55, z: 0 },
      { name: 'left_knee', x: 0.45, y: 0.72, z: 0 },
      { name: 'right_knee', x: 0.55, y: 0.72, z: 0 },
      { name: 'left_ankle', x: 0.45, y: 0.9, z: 0 },
      { name: 'right_ankle', x: 0.55, y: 0.9, z: 0 },
    ])

    const clock = new THREE.Clock()
    let raf = 0
    let lastPhoto = photoRef.current

    const onResize = () => {
      const w = mount.clientWidth || 1
      const h = mount.clientHeight || 1
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      renderer.setSize(w, h, false)
    }
    onResize()
    const ro = new ResizeObserver(onResize)
    ro.observe(mount)

    const tick = () => {
      raf = requestAnimationFrame(tick)
      const dt = clock.getDelta()
      if (lastPhoto !== photoRef.current) {
        lastPhoto = photoRef.current
        setPhoto(lastPhoto)
      }

      const data = poseRef.current
      if (data?.frames?.length && playingRef.current) {
        const stride = data.stride || 2
        const fps = Math.max(data.fps / stride || 15, 8)
        acc += dt
        const step = 1 / fps
        while (acc >= step) {
          acc -= step
          frameIdx = (frameIdx + 1) % data.frames.length
        }
        const landmarks = data.frames[frameIdx]?.landmarks
        if (landmarks?.length) applyPose(landmarks)
      }

      camera.position.x = Math.sin(clock.elapsedTime * 0.15) * 0.35
      camera.lookAt(0, 0.15, 0)
      renderer.render(scene, camera)
    }
    tick()

    return () => {
      cancelAnimationFrame(raf)
      ro.disconnect()
      renderer.dispose()
      mount.removeChild(renderer.domElement)
    }
  }, [])

  return <div className="viewport" ref={mountRef} />
}
