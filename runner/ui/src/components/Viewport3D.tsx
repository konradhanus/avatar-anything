import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { FBXLoader } from 'three/examples/jsm/loaders/FBXLoader.js'
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js'
import {
  ArrowLeftRight,
  Bone,
  Check,
  ChevronLeft,
  ChevronRight,
  Focus,
  Grid,
  Loader2,
  Maximize2,
  Minimize2,
  Moon,
  Pause,
  PersonStanding,
  Play,
  RotateCcw,
  RefreshCw,
  Trees,
  User,
} from 'lucide-react'
import {
  GlassButton,
  GlassButtonGroup,
  GlassButtonGroupItem,
  GlassButtonGroupSeparator,
  GlassButtonGroupText,
} from './liquid-glass'
import { OutdoorEnvironment } from './OutdoorScene'
import { api } from '../api'
import type { Artifact, NavItem } from '../types'

type EnvMode = 'studio' | 'outdoor'
type Stage08Target = 'character' | 'mannequin'

interface Viewport3DProps {
  artifact: Artifact | null
  allItems: NavItem[]
  compareMode: boolean
  compareLeftUrl: string | null
  compareRightUrl: string | null
  onChangeComparePair: (leftUrl: string | null, rightUrl: string | null) => void
  onNavigate: (delta: number) => void
  canApproveFs: boolean
  onApproveFs: () => void
  draftBannerHtml?: string | null
  runId?: string | null
  selectedStageId?: string | null
  hasRiggedCharacter?: boolean
  stage08Artifacts?: Artifact[]
  onSelectArtifactUrl?: (url: string) => void
}

function normalizeClipKey(s: string): string {
  return s
    .replace(/\s*\(\d+(\.\d+)?s\)\s*$/i, '')
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
}

function findMatchingClipIndex(clips: THREE.AnimationClip[], targetName?: string | null): number {
  if (!clips.length || !targetName) return 0
  const exact = clips.findIndex((c) => c.name === targetName)
  if (exact >= 0) return exact
  const want = normalizeClipKey(targetName)
  if (!want) return 0
  const norm = clips.findIndex((c) => normalizeClipKey(c.name) === want)
  if (norm >= 0) return norm
  const suffix = clips.findIndex((c) => {
    const k = normalizeClipKey(c.name)
    return k.endsWith(`_${want}`) || want.endsWith(`_${k}`)
  })
  if (suffix >= 0) return suffix
  const sub = clips.findIndex((c) => normalizeClipKey(c.name).includes(want))
  return sub >= 0 ? sub : 0
}

function configureModelShadows(root: THREE.Object3D) {
  root.traverse((obj) => {
    const m = obj as THREE.Mesh
    if (m.isMesh) {
      m.castShadow = true
      m.receiveShadow = true
      if ((obj as THREE.SkinnedMesh).isSkinnedMesh) {
        m.frustumCulled = false
      }
    }
  })
}

/**
 * Keeps raw HY-Motion .fbx mannequins centered at (0, *, 0) in-place by cancelling
 * horizontal world-XZ root translation while preserving authentic vertical world-Y motion.
 * That way toggling PostaÄ‡ <-> Manekin shows both synchronized in the exact same spot!
 */
function stabilizeFbxRootMotionInPlace(root: THREE.Object3D, clips: THREE.AnimationClip[]) {
  if (!clips.length) return
  root.updateMatrixWorld(true)
  const qParent = new THREE.Quaternion()
  const qParentInv = new THREE.Quaternion()
  const vLocal = new THREE.Vector3()
  const vWorld = new THREE.Vector3()

  for (const clip of clips) {
    for (const track of clip.tracks) {
      if (!track.name.endsWith('.position')) continue
      const vals = track.values
      if (!vals || vals.length < 6) continue

      const nodeName = track.name.slice(0, -'.position'.length)
      const bone = root.getObjectByName(nodeName)
      const isRootName = /(^|[:.])(pelvis|hips|mixamorig.*hips|root|bip01|skeleton_root)$/i.test(nodeName)

      const x0 = vals[0]
      const y0 = vals[1]
      const z0 = vals[2]
      let maxDrift = 0
      for (let i = 0; i < vals.length; i += 3) {
        const d = Math.hypot(vals[i] - x0, vals[i + 1] - y0, vals[i + 2] - z0)
        if (d > maxDrift) maxDrift = d
      }
      if (!isRootName && maxDrift < 0.25) continue

      if (bone && bone.parent) {
        bone.parent.getWorldQuaternion(qParent)
      } else {
        qParent.identity()
      }
      qParentInv.copy(qParent).invert()

      for (let i = 0; i < vals.length; i += 3) {
        vLocal.set(vals[i] - x0, vals[i + 1] - y0, vals[i + 2] - z0)
        vWorld.copy(vLocal).applyQuaternion(qParent)
        vWorld.x = 0
        vWorld.z = 0
        vLocal.copy(vWorld).applyQuaternion(qParentInv)
        vals[i] = x0 + vLocal.x
        vals[i + 1] = y0 + vLocal.y
        vals[i + 2] = z0 + vLocal.z
      }
    }
  }
}

function disposeGroup(grp: THREE.Group) {
  while (grp.children.length > 0) {
    const child = grp.children[0]
    grp.remove(child)
    child.traverse((obj) => {
      const m = obj as THREE.Mesh
      if (m.geometry) m.geometry.dispose()
      if (m.material) {
        const mats = Array.isArray(m.material) ? m.material : [m.material]
        mats.forEach((mat) => mat && mat.dispose && mat.dispose())
      }
    })
  }
}

function createLitScene(envTex: THREE.Texture | null) {
  const sc = new THREE.Scene()
  sc.background = new THREE.Color(0x111520)
  if (envTex) {
    sc.environment = envTex
    ;(sc as unknown as { environmentIntensity?: number }).environmentIntensity = 0.72
  }
  const gr = new THREE.GridHelper(6, 24, 0x3b4863, 0x1d2436)
  sc.add(gr)

  const studioLights = new THREE.Group()
  studioLights.name = 'StudioLights'
  const hm = new THREE.HemisphereLight(0xf6f9ff, 0x323a4f, 1.35)
  studioLights.add(hm)
  const kl = new THREE.DirectionalLight(0xfff6ea, 2.35)
  kl.position.set(2.8, 4.8, 4.2)
  studioLights.add(kl)
  const fl = new THREE.DirectionalLight(0xc9ddff, 1.15)
  fl.position.set(-3.5, 2.6, 2.5)
  studioLights.add(fl)
  const rl = new THREE.DirectionalLight(0x8bc2ff, 1.25)
  rl.position.set(-2.5, 3.6, -4.0)
  studioLights.add(rl)
  sc.add(studioLights)

  const gameEnv = new OutdoorEnvironment()
  sc.add(gameEnv.group)

  const grp = new THREE.Group()
  sc.add(grp)
  return { scene: sc, modelGroup: grp, grid: gr, studioLights, gameEnv }
}

function normalizeModel(root: THREE.Object3D): number {
  root.updateMatrixWorld(true)
  const box = new THREE.Box3().setFromObject(root)
  if (box.isEmpty()) return 1.8
  const size = box.getSize(new THREE.Vector3())
  const maxDim = Math.max(size.x, size.y, size.z, 0.001)
  const scale = 1.8 / maxDim
  root.scale.multiplyScalar(scale)

  root.updateMatrixWorld(true)
  const box2 = new THREE.Box3().setFromObject(root)
  const center = box2.getCenter(new THREE.Vector3())
  root.position.x -= center.x
  root.position.z -= center.z
  root.position.y -= box2.min.y

  root.updateMatrixWorld(true)
  const box3 = new THREE.Box3().setFromObject(root)
  return Math.max(0.2, box3.max.y - box3.min.y)
}

function formatOptionLabel(it: NavItem) {
  const name = it.art.label || it.art.filename
  const kind = it.art.type === 'image' ? '2D' : it.art.type === 'model3d' ? '3D' : 'plik'
  const sizeLabel = it.art.size_kb >= 1024 ? `${(it.art.size_kb / 1024).toFixed(1)} MB` : `${it.art.size_kb} KB`
  return `[${it.stageNum}] ${it.stageName} â€” ${name} (${kind}, ${sizeLabel})`
}

export function Viewport3D({
  artifact,
  allItems,
  compareMode,
  compareLeftUrl,
  compareRightUrl,
  onChangeComparePair,
  onNavigate,
  canApproveFs,
  onApproveFs,
  draftBannerHtml,
  runId = null,
  selectedStageId = null,
  hasRiggedCharacter = false,
  stage08Artifacts = [],
  onSelectArtifactUrl,
}: Viewport3DProps) {
  const fsBoxRef = useRef<HTMLDivElement>(null)
  const wrapRef = useRef<HTMLDivElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)

  const [envMode, setEnvMode] = useState<EnvMode>(() => {
    try {
      return localStorage.getItem('lg_viewport_env') === 'outdoor' ? 'outdoor' : 'studio'
    } catch {
      return 'studio'
    }
  })
  const [stage08Target, setStage08Target] = useState<Stage08Target>('character')
  const [stage08BindPose, setStage08BindPose] = useState(false)
  const [retargetBusy, setRetargetBusy] = useState(false)
  const [retargetError, setRetargetError] = useState<string | null>(null)

  const [wireframe, setWireframe] = useState(false)
  const [showSkeleton, setShowSkeleton] = useState(false)
  const [autoRotate, setAutoRotate] = useState(false)
  const [animPlaying, setAnimPlaying] = useState(true)
  const [animSpeed, setAnimSpeed] = useState(1.0)
  const [animClips, setAnimClips] = useState<Array<{ name: string; duration: number }>>([])
  const [selectedClipIdx, setSelectedClipIdx] = useState<number>(0)
  const [animTime, setAnimTime] = useState<number>(0)
  const [animDuration, setAnimDuration] = useState<number>(0)
  const [meshStats, setMeshStats] = useState('Brak zaladowanego pliku')
  const [compareSplit, setCompareSplit] = useState(0.5)
  const [leftStats, setLeftStats] = useState('')
  const [rightStats, setRightStats] = useState('')
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [draggingDivider, setDraggingDivider] = useState(false)

  const loadedCharGlbUrlRef = useRef<string | null>(null)
  const savedAnimTimeRef = useRef<number>(0)
  const preserveCameraRef = useRef<boolean>(false)

  const isStage08Anim = !compareMode && selectedStageId === '08_anim' && artifact?.ext === '.fbx'

  const compareLeftItem = useMemo(
    () => allItems.find((it) => it.art.url === compareLeftUrl) || allItems[0] || null,
    [allItems, compareLeftUrl],
  )
  const compareRightItem = useMemo(
    () => allItems.find((it) => it.art.url === compareRightUrl) || allItems[allItems.length - 1] || null,
    [allItems, compareRightUrl],
  )

  const stateRef = useRef({
    envMode: 'studio' as EnvMode,
    wireframe: false,
    showSkeleton: false,
    autoRotate: false,
    animPlaying: true,
    animSpeed: 1.0,
    compareMode: false,
    compareSplit: 0.5,
    leftIs3d: false,
    rightIs3d: false,
    hasFramedCompare: false,
  })
  stateRef.current.envMode = envMode
  stateRef.current.wireframe = wireframe
  stateRef.current.showSkeleton = showSkeleton
  stateRef.current.autoRotate = autoRotate
  stateRef.current.animPlaying = animPlaying
  stateRef.current.animSpeed = animSpeed
  stateRef.current.compareMode = compareMode
  stateRef.current.compareSplit = compareSplit
  stateRef.current.leftIs3d = compareLeftItem?.art?.type === 'model3d'
  stateRef.current.rightIs3d = compareRightItem?.art?.type === 'model3d'

  const threeRef = useRef<{
    renderer: THREE.WebGLRenderer
    camera: THREE.PerspectiveCamera
    controls: OrbitControls
    scene: THREE.Scene
    modelGroup: THREE.Group
    gridA: THREE.GridHelper
    studioLightsA: THREE.Group
    envA: OutdoorEnvironment
    sceneB: THREE.Scene
    modelGroupB: THREE.Group
    gridB: THREE.GridHelper
    studioLightsB: THREE.Group
    envB: OutdoorEnvironment
    skeletonA: THREE.SkeletonHelper | null
    skeletonB: THREE.SkeletonHelper | null
    mixerA: THREE.AnimationMixer | null
    mixerB: THREE.AnimationMixer | null
    clipsA: THREE.AnimationClip[]
    clipsB: THREE.AnimationClip[]
    actionA: THREE.AnimationAction | null
    actionB: THREE.AnimationAction | null
    rootA: THREE.Object3D | null
    rootB: THREE.Object3D | null
    cssW: number
    cssH: number
    tokens: { single: number; left: number; right: number }
    gltfLoader: GLTFLoader
    fbxLoader: FBXLoader
    objLoader: OBJLoader
  } | null>(null)

  const applyWireframeTo = useCallback((grp: THREE.Group, wf: boolean) => {
    grp.traverse((obj) => {
      const m = obj as THREE.Mesh
      if (m.isMesh && m.material) {
        const mats = Array.isArray(m.material) ? m.material : [m.material]
        mats.forEach((mat) => {
          if ('wireframe' in mat) (mat as THREE.MeshStandardMaterial).wireframe = wf
        })
      }
    })
  }, [])

  const frameCameraForHeight = useCallback((h = 1.8, frontAligned = false) => {
    const t = threeRef.current
    if (!t) return
    t.controls.target.set(0, h * 0.52, 0)
    if (frontAligned) {
      t.camera.position.set(0.0, h * 0.54, 3.05)
    } else {
      t.camera.position.set(0.85, h * 0.62, 3.05)
    }
    t.controls.update()
  }, [])

  const frameFaceCamera = useCallback(() => {
    const t = threeRef.current
    if (!t) return
    t.controls.target.set(0, 1.56, 0)
    t.camera.position.set(0.0, 1.58, 0.72)
    t.controls.update()
  }, [])

  const resizeThree = useCallback(() => {
    const t = threeRef.current
    const wrap = wrapRef.current
    if (!t || !wrap) return
    const rect = wrap.getBoundingClientRect()
    if (rect.width <= 0 || rect.height <= 0) return
    t.cssW = Math.max(1, Math.round(rect.width))
    t.cssH = Math.max(1, Math.round(rect.height))
    t.renderer.setSize(t.cssW, t.cssH, false)
    t.camera.aspect = t.cssW / t.cssH
    t.camera.updateProjectionMatrix()
  }, [])

  const applyEnvMode = useCallback((mode: EnvMode) => {
    const t = threeRef.current
    if (!t) return
    const isGame = mode === 'outdoor'
    const applyScene = (sc: THREE.Scene, gr: THREE.GridHelper, sl: THREE.Group, ge: OutdoorEnvironment) => {
      gr.visible = !isGame
      sl.visible = !isGame
      ge.group.visible = isGame
      sc.background = isGame ? null : new THREE.Color(0x111520)
      sc.fog = isGame ? ge.fog : null
      ;(sc as unknown as { environmentIntensity?: number }).environmentIntensity = isGame ? 0.42 : 0.72
    }
    applyScene(t.scene, t.gridA, t.studioLightsA, t.envA)
    applyScene(t.sceneB, t.gridB, t.studioLightsB, t.envB)
    t.renderer.toneMappingExposure = isGame ? 1.04 : 1.18
    t.controls.maxPolarAngle = isGame ? Math.PI * 0.492 : Math.PI
    t.controls.maxDistance = isGame ? 42 : 60
    t.controls.update()
  }, [])

  const syncAnimClipList = useCallback((activeIdx = 0) => {
    const t = threeRef.current
    if (!t) return
    const clips = stateRef.current.compareMode && t.clipsB.length > 0 ? t.clipsB : t.clipsA.length > 0 ? t.clipsA : t.clipsB
    setAnimClips(clips.map((c, idx) => ({ name: c.name || `clip_${idx + 1}`, duration: c.duration || 0 })))
    setSelectedClipIdx(clips.length > 0 ? Math.max(0, Math.min(activeIdx, clips.length - 1)) : 0)
  }, [])

  const clearSide = useCallback(
    (side: 'left' | 'right') => {
      const t = threeRef.current
      if (!t) return
      if (side === 'right') {
        disposeGroup(t.modelGroupB)
        if (t.skeletonB) {
          t.sceneB.remove(t.skeletonB)
          t.skeletonB = null
        }
        t.mixerB = null
        t.clipsB = []
        t.actionB = null
        t.rootB = null
      } else {
        disposeGroup(t.modelGroup)
        if (t.skeletonA) {
          t.scene.remove(t.skeletonA)
          t.skeletonA = null
        }
        t.mixerA = null
        t.clipsA = []
        t.actionA = null
        t.rootA = null
      }
      syncAnimClipList()
    },
    [syncAnimClipList],
  )

  // Initialize Three.js once
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.18
    renderer.shadowMap.enabled = true
    renderer.shadowMap.type = THREE.PCFSoftShadowMap

    // Procedural PBR Studio Environment (IBL) so skin, hair, metal & baked normal maps read crisply
    const pmrem = new THREE.PMREMGenerator(renderer)
    const roomEnv = new RoomEnvironment()
    const envRT = pmrem.fromScene(roomEnv, 0.04)
    roomEnv.dispose()
    pmrem.dispose()

    const leftRig = createLitScene(envRT.texture)
    const rightRig = createLitScene(envRT.texture)
    const camera = new THREE.PerspectiveCamera(42, 16 / 9, 0.05, 360)
    camera.position.set(1.8, 1.35, 2.4)
    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    controls.target.set(0, 0.9, 0)

    const inst = {
      renderer,
      camera,
      controls,
      scene: leftRig.scene,
      modelGroup: leftRig.modelGroup,
      gridA: leftRig.grid,
      studioLightsA: leftRig.studioLights,
      envA: leftRig.gameEnv,
      sceneB: rightRig.scene,
      modelGroupB: rightRig.modelGroup,
      gridB: rightRig.grid,
      studioLightsB: rightRig.studioLights,
      envB: rightRig.gameEnv,
      skeletonA: null as THREE.SkeletonHelper | null,
      skeletonB: null as THREE.SkeletonHelper | null,
      mixerA: null as THREE.AnimationMixer | null,
      mixerB: null as THREE.AnimationMixer | null,
      clipsA: [] as THREE.AnimationClip[],
      clipsB: [] as THREE.AnimationClip[],
      actionA: null as THREE.AnimationAction | null,
      actionB: null as THREE.AnimationAction | null,
      rootA: null as THREE.Object3D | null,
      rootB: null as THREE.Object3D | null,
      cssW: 1,
      cssH: 1,
      tokens: { single: 0, left: 0, right: 0 },
      gltfLoader: new GLTFLoader(),
      fbxLoader: new FBXLoader(),
      objLoader: new OBJLoader(),
    }
    threeRef.current = inst
    applyEnvMode(stateRef.current.envMode)

    const clock = new THREE.Clock()
    let elapsedSec = 0
    let rafId = 0
    let lastScrubSync = 0
    const tick = () => {
      rafId = requestAnimationFrame(tick)
      const rawDt = Math.min(clock.getDelta(), 0.1)
      elapsedSec += rawDt
      const dt = rawDt * (stateRef.current.animSpeed || 1.0)
      if (inst.mixerA && stateRef.current.animPlaying) inst.mixerA.update(dt)
      if (inst.mixerB && stateRef.current.animPlaying) inst.mixerB.update(dt)
      if (stateRef.current.envMode === 'outdoor') {
        inst.envA.update(elapsedSec)
        if (stateRef.current.compareMode) inst.envB.update(elapsedSec)
      }
      const now = performance.now()
      if (now - lastScrubSync > 65) {
        const activeAct = stateRef.current.compareMode && inst.actionB ? inst.actionB : inst.actionA || inst.actionB
        if (activeAct) {
          const dur = activeAct.getClip().duration || 0
          setAnimDuration(dur)
          setAnimTime(dur > 0 ? activeAct.time % dur : 0)
        }
        lastScrubSync = now
      }
      inst.controls.autoRotate = stateRef.current.autoRotate
      inst.controls.update()

      if (canvas.style.display !== 'none') {
        if (stateRef.current.compareMode) {
          const w = inst.cssW
          const h = inst.cssH
          const splitPx = Math.max(0, Math.min(w, Math.round(w * stateRef.current.compareSplit)))
          renderer.autoClear = false
          renderer.setScissorTest(false)
          renderer.setViewport(0, 0, w, h)
          renderer.clear(true, true, true)
          renderer.setScissorTest(true)
          if (stateRef.current.leftIs3d && splitPx > 0) {
            renderer.setScissor(0, 0, splitPx, h)
            renderer.clearDepth()
            renderer.render(inst.scene, camera)
          }
          if (stateRef.current.rightIs3d && splitPx < w) {
            renderer.setScissor(splitPx, 0, w - splitPx, h)
            renderer.clearDepth()
            renderer.render(inst.sceneB, camera)
          }
          renderer.setScissorTest(false)
        } else {
          renderer.autoClear = true
          renderer.setScissorTest(false)
          renderer.setViewport(0, 0, inst.cssW, inst.cssH)
          renderer.render(inst.scene, camera)
        }
      }
    }
    tick()

    const ro = new ResizeObserver(() => resizeThree())
    if (wrapRef.current) ro.observe(wrapRef.current)
    window.addEventListener('resize', resizeThree)
    resizeThree()

    return () => {
      cancelAnimationFrame(rafId)
      ro.disconnect()
      window.removeEventListener('resize', resizeThree)
      disposeGroup(inst.modelGroup)
      disposeGroup(inst.modelGroupB)
      inst.envA.dispose()
      inst.envB.dispose()
      envRT.dispose()
      controls.dispose()
      renderer.dispose()
      threeRef.current = null
    }
  }, [resizeThree, applyEnvMode])

  // Sync Game Scenery / Studio background mode across all stages
  useEffect(() => {
    try {
      localStorage.setItem('lg_viewport_env', envMode)
    } catch {}
    applyEnvMode(envMode)
  }, [envMode, applyEnvMode])

  // Sync wireframe & skeleton visibility
  useEffect(() => {
    const t = threeRef.current
    if (!t) return
    applyWireframeTo(t.modelGroup, wireframe)
    applyWireframeTo(t.modelGroupB, wireframe)
  }, [wireframe, applyWireframeTo])

  useEffect(() => {
    const t = threeRef.current
    if (!t) return
    if (t.skeletonA) t.skeletonA.visible = showSkeleton
    if (t.skeletonB) t.skeletonB.visible = showSkeleton
  }, [showSkeleton])

  const computeAndAttachMetrics = useCallback(
    (root: THREE.Object3D, clips: THREE.AnimationClip[], side: 'left' | 'right', initialClipIdx = 0, initialTime = 0) => {
      const t = threeRef.current
      if (!t) return { summary: '', fullSummary: '' }
      let meshes = 0,
        verts = 0,
        tris = 0,
        bones = 0,
        hasSkinned = false
      root.traverse((obj) => {
        const m = obj as THREE.Mesh
        if (m.isMesh && m.geometry) {
          meshes++
          const pos = m.geometry.attributes.position
          if (pos) verts += pos.count
          if (m.geometry.index) tris += Math.floor(m.geometry.index.count / 3)
          else if (pos) tris += Math.floor(pos.count / 3)
          if ((obj as THREE.SkinnedMesh).isSkinnedMesh) hasSkinned = true
        }
        if ((obj as THREE.Bone).isBone) bones++
      })
      if (bones > 0) {
        const sh = new THREE.SkeletonHelper(root)
        sh.visible = stateRef.current.showSkeleton
        if (side === 'right') {
          t.sceneB.add(sh)
          t.skeletonB = sh
        } else {
          t.scene.add(sh)
          t.skeletonA = sh
        }
      }
      const parts = [`${verts.toLocaleString()} verts`, `${tris.toLocaleString()} tris`]
      if (bones > 0) parts.push(`${bones} kosci${hasSkinned ? ' (skinned)' : ''}`)
      let safeIdx = 0
      if (clips && clips.length > 0) {
        parts.push(`${clips.length} anim`)
        safeIdx = Math.max(0, Math.min(initialClipIdx, clips.length - 1))
        const clip = clips[safeIdx]
        const mx = new THREE.AnimationMixer(root)
        const act = mx.clipAction(clip)
        act.play()
        if (initialTime > 0 && clip.duration > 0) {
          act.time = initialTime % clip.duration
          mx.update(0)
        }
        setAnimDuration(clip.duration || 0)
        setAnimTime(clip.duration > 0 ? act.time % clip.duration : 0)
        if (side === 'right') {
          t.mixerB = mx
          t.clipsB = clips
          t.actionB = act
          t.rootB = root
        } else {
          t.mixerA = mx
          t.clipsA = clips
          t.actionA = act
          t.rootA = root
        }
        setAnimPlaying(true)
      } else {
        if (side === 'right') {
          t.clipsB = []
          t.actionB = null
          t.rootB = null
        } else {
          t.clipsA = []
          t.actionA = null
          t.rootA = null
        }
      }
      syncAnimClipList(safeIdx)
      return { summary: parts.join(' Â· '), fullSummary: [`${meshes} mesh`, ...parts].join(' Â· ') }
    },
    [syncAnimClipList],
  )

  const selectClipIndex = useCallback((idx: number, seekTime?: number) => {
    setSelectedClipIdx(idx)
    const t = threeRef.current
    if (!t) return
    const apply = (
      mx: THREE.AnimationMixer | null,
      clips: THREE.AnimationClip[],
      rootObj: THREE.Object3D | null,
      curAct: THREE.AnimationAction | null,
      setAct: (a: THREE.AnimationAction | null) => void,
    ) => {
      if (!mx || clips.length === 0) return
      if (idx < 0) {
        mx.stopAllAction()
        setAct(null)
        rootObj?.traverse((o) => {
          const sk = o as THREE.SkinnedMesh
          if (sk.isSkinnedMesh && sk.skeleton) sk.skeleton.pose()
        })
        return
      }
      const clip = clips[Math.min(idx, clips.length - 1)]
      if (!clip) return
      const nextAct = mx.clipAction(clip)
      nextAct.reset().setEffectiveTimeScale(1.0).setEffectiveWeight(1.0).play()
      if (seekTime !== undefined && seekTime > 0 && clip.duration > 0) {
        nextAct.time = seekTime % clip.duration
        mx.update(0)
      } else if (curAct && curAct !== nextAct) {
        nextAct.crossFadeFrom(curAct, 0.2, false)
      }
      setAnimDuration(clip.duration || 0)
      setAnimTime(clip.duration > 0 ? nextAct.time % clip.duration : 0)
      setAct(nextAct)
    }
    apply(t.mixerA, t.clipsA, t.rootA, t.actionA, (a) => { t.actionA = a })
    apply(t.mixerB, t.clipsB, t.rootB, t.actionB, (a) => { t.actionB = a })
    if (idx >= 0) setAnimPlaying(true)
  }, [])

  const load3dFile = useCallback(
    (art: Artifact, onOk: (root: THREE.Object3D, clips: THREE.AnimationClip[]) => void, onErr: (msg: string) => void) => {
      const t = threeRef.current
      if (!t) return
      const url = `${art.url}?t=${Date.now()}`
      const errCb = (err: unknown) => onErr(err instanceof Error ? err.message : String(err))
      if (art.ext === '.glb' || art.ext === '.gltf') {
        t.gltfLoader.load(url, (gltf) => onOk(gltf.scene, gltf.animations || []), undefined, errCb)
      } else if (art.ext === '.fbx') {
        t.fbxLoader.load(url, (fbx) => onOk(fbx, fbx.animations || []), undefined, errCb)
      } else if (art.ext === '.obj') {
        t.objLoader.load(url, (obj) => onOk(obj, []), undefined, errCb)
      }
    },
    [],
  )

  // Single mode loading (including live Stage 08 Character vs Mannequin switching)
  useEffect(() => {
    const t = threeRef.current
    if (!t || compareMode) return
    clearSide('right')
    if (!artifact) {
      loadedCharGlbUrlRef.current = null
      setRetargetBusy(false)
      setRetargetError(null)
      clearSide('left')
      setMeshStats('Brak zaladowanego pliku')
      return
    }
    if (artifact.type === 'image') {
      loadedCharGlbUrlRef.current = null
      setRetargetBusy(false)
      setRetargetError(null)
      clearSide('left')
      setMeshStats(`${artifact.filename} Â· ${artifact.size_kb} KB`)
      return
    }
    if (artifact.type !== 'model3d') {
      loadedCharGlbUrlRef.current = null
      setRetargetBusy(false)
      setRetargetError(null)
      clearSide('left')
      setMeshStats(`${artifact.filename} Â· ${artifact.size_kb} KB`)
      return
    }

    requestAnimationFrame(() => resizeThree())
    const token = ++t.tokens.single
    const wantCharacterRetarget = isStage08Anim && stage08Target === 'character' && hasRiggedCharacter && Boolean(runId)

    const loadRawArtifact = (prefixLabel?: string) => {
      loadedCharGlbUrlRef.current = null
      clearSide('left')
      setMeshStats(`Ladowanie ${artifact.filename}...`)
      load3dFile(
        artifact,
        (root, clips) => {
          if (!threeRef.current || threeRef.current.tokens.single !== token || stateRef.current.compareMode) {
            disposeGroup(new THREE.Group().add(root))
            return
          }
          configureModelShadows(root)
          threeRef.current.modelGroup.add(root)
          const h = normalizeModel(root)
          if (artifact.ext === '.fbx' && clips.length > 0) {
            stabilizeFbxRootMotionInPlace(root, clips)
          }
          if (!preserveCameraRef.current) frameCameraForHeight(h, false)
          preserveCameraRef.current = false
          applyWireframeTo(threeRef.current.modelGroup, stateRef.current.wireframe)
          const seekT = savedAnimTimeRef.current
          savedAnimTimeRef.current = 0
          const m = computeAndAttachMetrics(root, clips, 'left', 0, seekT)
          setStage08BindPose(false)
          setMeshStats(prefixLabel ? `${prefixLabel} Â· ${m.fullSummary}` : m.fullSummary)
        },
        (msg) => {
          if (threeRef.current?.tokens.single === token) setMeshStats(`Blad 3D: ${msg}`)
        },
      )
    }

    if (wantCharacterRetarget && runId) {
      setRetargetError(null)
      const busyTimer = window.setTimeout(() => {
        if (threeRef.current?.tokens.single === token) setRetargetBusy(true)
      }, 140)
      if (!loadedCharGlbUrlRef.current) {
        setMeshStats(`Nakladanie ruchu ${artifact.label || artifact.filename} na postac...`)
      }

      api
        .retargetPreview(runId, artifact.rel_path, artifact.label)
        .then((res) => {
          window.clearTimeout(busyTimer)
          if (!threeRef.current || threeRef.current.tokens.single !== token || stateRef.current.compareMode) return
          setRetargetBusy(false)

          // Zero-latency clip switch when the same multi-clip character GLB is already loaded!
          if (
            loadedCharGlbUrlRef.current === res.url &&
            threeRef.current.clipsA.length > 0 &&
            threeRef.current.modelGroup.children.length > 0
          ) {
            const matchIdx = findMatchingClipIndex(threeRef.current.clipsA, res.clip_name || artifact.label)
            const seekT = savedAnimTimeRef.current
            savedAnimTimeRef.current = 0
            preserveCameraRef.current = false
            setStage08BindPose(false)
            selectClipIndex(matchIdx, seekT > 0 ? seekT : undefined)
            return
          }

          clearSide('left')
          loadedCharGlbUrlRef.current = null
          setMeshStats(`Ladowanie postaci (${res.clip_name || artifact.label})...`)
          const glbUrl = `${res.url}?t=${Date.now()}`
          threeRef.current.gltfLoader.load(
            glbUrl,
            (gltf) => {
              if (!threeRef.current || threeRef.current.tokens.single !== token || stateRef.current.compareMode) {
                disposeGroup(new THREE.Group().add(gltf.scene))
                return
              }
              configureModelShadows(gltf.scene)
              threeRef.current.modelGroup.add(gltf.scene)
              const h = normalizeModel(gltf.scene)
              if (!preserveCameraRef.current) frameCameraForHeight(h, false)
              preserveCameraRef.current = false
              applyWireframeTo(threeRef.current.modelGroup, stateRef.current.wireframe)
              const clips = gltf.animations || []
              const matchIdx = findMatchingClipIndex(clips, res.clip_name || artifact.label)
              const seekT = savedAnimTimeRef.current
              savedAnimTimeRef.current = 0
              const m = computeAndAttachMetrics(gltf.scene, clips, 'left', matchIdx, seekT)
              loadedCharGlbUrlRef.current = res.url
              setStage08BindPose(false)
              const srcTag =
                res.source === 'export' ? 'Postac (09)' : res.source === 'cache' ? 'Postac (cache)' : 'Postac (live)'
              setMeshStats(`${srcTag} Â· ${m.fullSummary}`)
            },
            undefined,
            (err) => {
              if (!threeRef.current || threeRef.current.tokens.single !== token) return
              const msg = err instanceof Error ? err.message : String(err)
              setRetargetError(`Blad ladowania podgladu postaci: ${msg}`)
              loadRawArtifact('Manekin HY-Motion')
            },
          )
        })
        .catch((err) => {
          window.clearTimeout(busyTimer)
          if (!threeRef.current || threeRef.current.tokens.single !== token || stateRef.current.compareMode) return
          setRetargetBusy(false)
          setRetargetError(err instanceof Error ? err.message : String(err))
          loadRawArtifact('Manekin HY-Motion')
        })
      return () => {
        window.clearTimeout(busyTimer)
      }
    }

    setRetargetBusy(false)
    setRetargetError(null)
    loadRawArtifact(isStage08Anim ? 'Manekin HY-Motion' : undefined)
  }, [
    artifact,
    compareMode,
    isStage08Anim,
    stage08Target,
    hasRiggedCharacter,
    runId,
    clearSide,
    resizeThree,
    load3dFile,
    frameCameraForHeight,
    applyWireframeTo,
    computeAndAttachMetrics,
    selectClipIndex,
  ])

  // Compare mode loading
  useEffect(() => {
    const t = threeRef.current
    if (!t || !compareMode) return
    loadedCharGlbUrlRef.current = null
    setRetargetBusy(false)
    setRetargetError(null)
    stateRef.current.hasFramedCompare = false
    requestAnimationFrame(() => resizeThree())

    // Load Left
    const leftArt = compareLeftItem?.art || null
    const tokL = ++t.tokens.left
    if (!leftArt || leftArt.type !== 'model3d') {
      clearSide('left')
      setLeftStats(leftArt ? `${leftArt.type === 'image' ? '2D Â· ' : ''}${leftArt.size_kb} KB` : '')
    } else {
      clearSide('left')
      setLeftStats('Ladowanie...')
      load3dFile(
        leftArt,
        (root, clips) => {
          if (!threeRef.current || threeRef.current.tokens.left !== tokL || !stateRef.current.compareMode) {
            disposeGroup(new THREE.Group().add(root))
            return
          }
          configureModelShadows(root)
          threeRef.current.modelGroup.add(root)
          const h = normalizeModel(root)
          applyWireframeTo(threeRef.current.modelGroup, stateRef.current.wireframe)
          const m = computeAndAttachMetrics(root, clips, 'left')
          setLeftStats(m.summary)
          if (!stateRef.current.hasFramedCompare) {
            frameCameraForHeight(h, compareRightItem?.art?.type === 'image')
            stateRef.current.hasFramedCompare = true
          }
        },
        (msg) => {
          if (threeRef.current?.tokens.left === tokL) setLeftStats(`Blad: ${msg}`)
        },
      )
    }

    // Load Right
    const rightArt = compareRightItem?.art || null
    const tokR = ++t.tokens.right
    if (!rightArt || rightArt.type !== 'model3d') {
      clearSide('right')
      setRightStats(rightArt ? `${rightArt.type === 'image' ? '2D Â· ' : ''}${rightArt.size_kb} KB` : '')
    } else {
      clearSide('right')
      setRightStats('Ladowanie...')
      load3dFile(
        rightArt,
        (root, clips) => {
          if (!threeRef.current || threeRef.current.tokens.right !== tokR || !stateRef.current.compareMode) {
            disposeGroup(new THREE.Group().add(root))
            return
          }
          configureModelShadows(root)
          threeRef.current.modelGroupB.add(root)
          const h = normalizeModel(root)
          applyWireframeTo(threeRef.current.modelGroupB, stateRef.current.wireframe)
          const m = computeAndAttachMetrics(root, clips, 'right')
          setRightStats(m.summary)
          if (!stateRef.current.hasFramedCompare) {
            frameCameraForHeight(h, compareLeftItem?.art?.type === 'image')
            stateRef.current.hasFramedCompare = true
          }
        },
        (msg) => {
          if (threeRef.current?.tokens.right === tokR) setRightStats(`Blad: ${msg}`)
        },
      )
    }
  }, [compareMode, compareLeftItem, compareRightItem, clearSide, resizeThree, load3dFile, frameCameraForHeight, applyWireframeTo, computeAndAttachMetrics])

  const toggleFullscreen = useCallback(async () => {
    const box = fsBoxRef.current
    if (!box) return
    if (document.fullscreenElement === box) {
      await document.exitFullscreen()
      return
    }
    if (isFullscreen) {
      setIsFullscreen(false)
      requestAnimationFrame(() => resizeThree())
      return
    }
    if (box.requestFullscreen) {
      try {
        await box.requestFullscreen()
        return
      } catch {
        // Fallback to CSS expanded
      }
    }
    setIsFullscreen(true)
    requestAnimationFrame(() => resizeThree())
  }, [isFullscreen, resizeThree])

  useEffect(() => {
    const onFs = () => {
      const active = document.fullscreenElement === fsBoxRef.current
      setIsFullscreen(active)
      requestAnimationFrame(() => resizeThree())
      setTimeout(() => resizeThree(), 120)
    }
    document.addEventListener('fullscreenchange', onFs)
    return () => document.removeEventListener('fullscreenchange', onFs)
  }, [resizeThree])

  // Split divider pointer drag
  const updateSplitFromX = useCallback((clientX: number) => {
    const rect = wrapRef.current?.getBoundingClientRect()
    if (!rect || rect.width <= 0) return
    setCompareSplit(Math.max(0.04, Math.min(0.96, (clientX - rect.left) / rect.width)))
  }, [])

  const show3dCanvas = compareMode
    ? compareLeftItem?.art?.type === 'model3d' || compareRightItem?.art?.type === 'model3d'
    : artifact?.type === 'model3d'

  const navIdx = compareMode
    ? allItems.findIndex((it) => it.art.url === compareRightItem?.art?.url)
    : allItems.findIndex((it) => it.art.url === artifact?.url)
  const curIdx = navIdx >= 0 ? navIdx : Math.max(0, allItems.length - 1)
  const navLabel =
    allItems.length === 0
      ? '0/0'
      : compareMode
        ? `A/B Â· ${curIdx + 1}/${allItems.length}`
        : `${curIdx + 1}/${allItems.length} (${allItems[curIdx]?.stageNum || ''})`
  const prevDisabled = compareMode ? curIdx <= 1 : curIdx <= 0
  const nextDisabled = allItems.length === 0 || curIdx >= allItems.length - 1

  const splitPct = `${(compareSplit * 100).toFixed(2)}%`
  const rightInset = `${((1 - compareSplit) * 100).toFixed(2)}%`

  return (
    <div ref={fsBoxRef} className={`lg-viewport-fs flex flex-col overflow-hidden rounded-[22px] border border-black/10 bg-[#0a0c12] dark:border-white/12 ${isFullscreen ? 'is-expanded' : ''}`}>
      {/* Split-screen Compare Bar */}
      {compareMode && (
        <div className="grid grid-cols-1 items-center gap-2 border-b border-white/10 bg-black/50 px-3.5 py-2.5 backdrop-blur-md lg:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
          <div className="flex min-w-0 items-center gap-2">
            <span className="shrink-0 rounded-full border border-sky-400/40 bg-sky-500/20 px-2.5 py-0.5 font-mono-code text-[11px] font-semibold text-sky-300">
              A Â· Lewo
            </span>
            <select
              value={compareLeftItem?.art.url || ''}
              onChange={(e) => onChangeComparePair(e.target.value, compareRightItem?.art.url || null)}
              className="h-8 w-full min-w-0 rounded-full border border-white/15 bg-white/10 px-3 text-xs text-white outline-none focus:border-sky-400"
            >
              {allItems.map((it) => (
                <option key={it.art.url} value={it.art.url} className="bg-neutral-900 text-white">
                  {formatOptionLabel(it)}
                </option>
              ))}
            </select>
          </div>
          <div className="flex items-center justify-center gap-1.5">
            <GlassButtonGroup size="sm" material="clear" aria-label="Akcje porownania">
              <GlassButtonGroupItem
                aria-label="Zamien strony A i B"
                onClick={() => onChangeComparePair(compareRightItem?.art.url || null, compareLeftItem?.art.url || null)}
              >
                <ArrowLeftRight />
              </GlassButtonGroupItem>
              <GlassButtonGroupSeparator />
              <GlassButtonGroupItem
                onClick={() => {
                  const r = Math.max(1, curIdx)
                  if (allItems[r - 1] && allItems[r]) onChangeComparePair(allItems[r - 1].art.url, allItems[r].art.url)
                }}
              >
                Poprz / Obecny
              </GlassButtonGroupItem>
              <GlassButtonGroupSeparator />
              <GlassButtonGroupItem onClick={() => setCompareSplit(0.5)}>50%</GlassButtonGroupItem>
            </GlassButtonGroup>
          </div>
          <div className="flex min-w-0 items-center gap-2">
            <span className="shrink-0 rounded-full border border-amber-400/45 bg-amber-500/20 px-2.5 py-0.5 font-mono-code text-[11px] font-semibold text-amber-300">
              B Â· Prawo
            </span>
            <select
              value={compareRightItem?.art.url || ''}
              onChange={(e) => onChangeComparePair(compareLeftItem?.art.url || null, e.target.value)}
              className="h-8 w-full min-w-0 rounded-full border border-white/15 bg-white/10 px-3 text-xs text-white outline-none focus:border-amber-400"
            >
              {allItems.map((it) => (
                <option key={it.art.url} value={it.art.url} className="bg-neutral-900 text-white">
                  {formatOptionLabel(it)}
                </option>
              ))}
            </select>
          </div>
        </div>
      )}

      {/* Main Viewport Canvas Area */}
      <div
        ref={wrapRef}
        onDoubleClick={toggleFullscreen}
        className="lg-viewport-stage relative flex h-[480px] w-full items-center justify-center overflow-hidden bg-[#0a0c12]"
      >
        <canvas
          ref={canvasRef}
          aria-label="Interaktywny podglad 3D modelu"
          style={{ display: show3dCanvas ? 'block' : 'none', width: '100%', height: '100%' }}
        />

        {/* Subtle outdoor scenery badge & Stage 08 live retargeting overlay */}
        {show3dCanvas && !compareMode && envMode === 'outdoor' && (
          <div className="pointer-events-none absolute top-3 left-3 z-[7] flex items-center gap-1.5 rounded-full border border-emerald-300/35 bg-black/55 px-3 py-1 font-mono-code text-[11px] text-emerald-100 backdrop-blur-md">
            <Trees className="size-3.5 text-emerald-300" />
            <span>Outdoor Â· Golden Hour Turntable</span>
          </div>
        )}

        {isStage08Anim && show3dCanvas && (
          <div className="pointer-events-none absolute top-3 right-3 z-[7] flex items-center gap-1.5 rounded-full border border-white/25 bg-black/60 px-3 py-1 font-mono-code text-[11px] text-white backdrop-blur-md">
            {stage08Target === 'character' && hasRiggedCharacter ? (
              <>
                <User className="size-3.5 text-sky-300" />
                <span>Postac Â· {artifact?.label || artifact?.filename}</span>
              </>
            ) : (
              <>
                <PersonStanding className="size-3.5 text-amber-300" />
                <span>Manekin HY-Motion Â· {artifact?.label || artifact?.filename}</span>
              </>
            )}
          </div>
        )}

        {retargetBusy && (
          <div className="pointer-events-none absolute top-3 left-1/2 z-[10] flex -translate-x-1/2 items-center gap-2 rounded-full border border-sky-400/45 bg-black/75 px-4 py-1.5 text-xs font-medium text-sky-100 shadow-lg backdrop-blur-md">
            <Loader2 className="size-3.5 animate-spin text-sky-400" />
            <span>Nakladanie animacji na postac (~2s)...</span>
          </div>
        )}

        {retargetError && !retargetBusy && (
          <div className="absolute bottom-3 left-3 z-[10] max-w-md rounded-xl border border-amber-400/45 bg-black/80 px-3 py-1.5 text-[11.5px] text-amber-200 backdrop-blur-md">
            Podglad postaci niedostepny ({retargetError}) â€” pokazano manekina.
          </div>
        )}

        {/* Single 2D image preview */}
        {!compareMode && artifact?.type === 'image' && (
          <img
            src={`${artifact.url}?t=${artifact.created_at || 1}`}
            alt={artifact.label || artifact.filename}
            className="max-h-full max-w-full object-contain select-none"
          />
        )}

        {/* Empty / non-previewable placeholder */}
        {!compareMode && (!artifact || artifact.type === 'file') && (
          <div className="max-w-md px-6 text-center text-sm leading-relaxed text-neutral-400">
            {artifact ? (
              <>
                Wygenerowany plik: <strong className="text-white">{artifact.filename}</strong> ({artifact.size_kb} KB). Uzyj przycisku <strong className="text-white">Pobierz</strong>.
              </>
            ) : draftBannerHtml ? (
              <span>{draftBannerHtml}</span>
            ) : (
              <>
                Wpisz opis postaci powyzej i kliknij <strong className="text-white">Uruchom pipeline</strong>. Kazdy koncept 2D, siatka 3D (.glb) i animacja (.fbx) pojawia sie tutaj automatycznie na zywo.
              </>
            )}
          </div>
        )}

        {/* Compare Mode 2D clipped image layers + corner glass badges + draggable split line */}
        {compareMode && (
          <>
            {compareLeftItem?.art?.type === 'image' && (
              <div
                className="pointer-events-none absolute inset-0 z-[4] flex items-center justify-center bg-[#0a0c12]"
                style={{ clipPath: `inset(0 ${rightInset} 0 0)` }}
              >
                <img
                  src={`${compareLeftItem.art.url}?t=${compareLeftItem.art.created_at || 1}`}
                  alt={compareLeftItem.art.filename}
                  className="max-h-full max-w-full object-contain select-none"
                />
              </div>
            )}
            {compareRightItem?.art?.type === 'image' && (
              <div
                className="pointer-events-none absolute inset-0 z-[4] flex items-center justify-center bg-[#0a0c12]"
                style={{ clipPath: `inset(0 0 0 ${splitPct})` }}
              >
                <img
                  src={`${compareRightItem.art.url}?t=${compareRightItem.art.created_at || 1}`}
                  alt={compareRightItem.art.filename}
                  className="max-h-full max-w-full object-contain select-none"
                />
              </div>
            )}

            {compareLeftItem && (
              <div className="pointer-events-none absolute top-3 left-3 z-[8] max-w-[44%] truncate rounded-full border border-sky-400/40 bg-black/70 px-3 py-1 font-mono-code text-[11px] text-white backdrop-blur-md">
                A Â· [{compareLeftItem.stageNum}] {compareLeftItem.art.filename}
                {leftStats ? ` Â· ${leftStats}` : ''}
              </div>
            )}
            {compareRightItem && (
              <div className="pointer-events-none absolute top-3 right-3 z-[8] max-w-[44%] truncate rounded-full border border-amber-400/45 bg-black/70 px-3 py-1 font-mono-code text-[11px] text-white backdrop-blur-md">
                B Â· [{compareRightItem.stageNum}] {compareRightItem.art.filename}
                {rightStats ? ` Â· ${rightStats}` : ''}
              </div>
            )}

            <div
              role="slider"
              tabIndex={0}
              aria-label="Przeciagnij aby porownac A i B"
              aria-valuemin={4}
              aria-valuemax={96}
              aria-valuenow={Math.round(compareSplit * 100)}
              style={{ left: splitPct }}
              onPointerDown={(e) => {
                e.preventDefault()
                e.stopPropagation()
                setDraggingDivider(true)
                e.currentTarget.setPointerCapture(e.pointerId)
                updateSplitFromX(e.clientX)
              }}
              onPointerMove={(e) => {
                if (!draggingDivider) return
                e.preventDefault()
                updateSplitFromX(e.clientX)
              }}
              onPointerUp={(e) => {
                setDraggingDivider(false)
                try { e.currentTarget.releasePointerCapture(e.pointerId) } catch {}
              }}
              onDoubleClick={(e) => {
                e.stopPropagation()
                setCompareSplit(0.5)
              }}
              onKeyDown={(e) => {
                const step = e.shiftKey ? 0.1 : 0.02
                if (e.key === 'ArrowLeft') setCompareSplit((v) => Math.max(0.04, v - step))
                if (e.key === 'ArrowRight') setCompareSplit((v) => Math.min(0.96, v + step))
              }}
              className="absolute top-0 bottom-0 z-[12] flex w-8 -translate-x-1/2 cursor-ew-resize items-center justify-center touch-none select-none"
            >
              <div className="pointer-events-none absolute top-0 bottom-0 left-1/2 w-[2px] -translate-x-1/2 bg-gradient-to-b from-sky-400 via-white to-amber-400 shadow-[0_0_12px_rgba(50,145,255,0.8)]" />
              <div
                className={`relative flex size-9 items-center justify-center rounded-full border border-white/50 bg-white/20 text-white shadow-xl backdrop-blur-md transition-transform ${
                  draggingDivider ? 'scale-110 bg-sky-500/80' : 'hover:scale-105'
                }`}
              >
                <ArrowLeftRight className="size-4" />
              </div>
            </div>
          </>
        )}
      </div>

      {/* Bottom Floating Liquid Glass Viewport Dock */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/10 bg-neutral-950/85 px-3 py-2 backdrop-blur-md">
        <div className="flex flex-wrap items-center gap-2">
          <GlassButtonGroup size="sm" material="clear" aria-label="Nawigacja wynikow">
            <GlassButtonGroupItem aria-label="Poprzedni wynik" disabled={prevDisabled} onClick={() => onNavigate(-1)}>
              <ChevronLeft />
            </GlassButtonGroupItem>
            <GlassButtonGroupSeparator />
            <GlassButtonGroupText className="font-mono-code text-[11px]">{navLabel}</GlassButtonGroupText>
            <GlassButtonGroupSeparator />
            <GlassButtonGroupItem aria-label="Nastepny wynik" disabled={nextDisabled} onClick={() => onNavigate(1)}>
              <ChevronRight />
            </GlassButtonGroupItem>
          </GlassButtonGroup>

          {canApproveFs && isFullscreen && (
            <GlassButton size="sm" material="tinted" pull={false} className="bg-emerald-500 text-white" icon={<Check />} onClick={onApproveFs}>
              Zatwierdz i dalej
            </GlassButton>
          )}

          <GlassButtonGroup size="sm" material="clear" aria-label="Sterowanie kamera 3D">
            <GlassButtonGroupItem
              reveal="Siatka"
              aria-pressed={wireframe}
              className={wireframe ? 'text-sky-400' : ''}
              onClick={() => setWireframe((v) => !v)}
            >
              <Grid />
            </GlassButtonGroupItem>
            <GlassButtonGroupItem
              reveal="Kosci"
              aria-pressed={showSkeleton}
              className={showSkeleton ? 'text-sky-400' : ''}
              onClick={() => setShowSkeleton((v) => !v)}
            >
              <Bone />
            </GlassButtonGroupItem>
            <GlassButtonGroupItem
              reveal="Obrot"
              aria-pressed={autoRotate}
              className={autoRotate ? 'text-sky-400' : ''}
              onClick={() => setAutoRotate((v) => !v)}
            >
              <RefreshCw />
            </GlassButtonGroupItem>
            <GlassButtonGroupSeparator />
            <GlassButtonGroupItem reveal="Twarz" onClick={frameFaceCamera}>
              <Focus />
            </GlassButtonGroupItem>
            <GlassButtonGroupItem
              reveal="Reset"
              onClick={() =>
                frameCameraForHeight(
                  1.8,
                  compareMode && (compareLeftItem?.art?.type === 'image' || compareRightItem?.art?.type === 'image'),
                )
              }
            >
              <RotateCcw />
            </GlassButtonGroupItem>
            <GlassButtonGroupSeparator />
            <GlassButtonGroupItem reveal={isFullscreen ? 'Zamknij' : 'Pelny ekran'} onClick={toggleFullscreen}>
              {isFullscreen ? <Minimize2 /> : <Maximize2 />}
            </GlassButtonGroupItem>
          </GlassButtonGroup>

          {show3dCanvas && (
            <GlassButtonGroup size="sm" material="clear" aria-label="Tlo i sceneria 3D">
              <GlassButtonGroupItem
                aria-pressed={envMode === 'studio'}
                className={envMode === 'studio' ? 'font-semibold text-sky-400' : ''}
                title="Czyste ciemne tlo studyjne bez scenerii"
                onClick={() => setEnvMode('studio')}
              >
                <Moon /> Czarne tlo
              </GlassButtonGroupItem>
              <GlassButtonGroupSeparator />
              <GlassButtonGroupItem
                aria-pressed={envMode === 'outdoor'}
                className={envMode === 'outdoor' ? 'font-semibold text-emerald-400' : ''}
                title="Outdoor golden-hour daylight lighting and ground plinth"
                onClick={() => setEnvMode('outdoor')}
              >
                <Trees /> Sceneria gry
              </GlassButtonGroupItem>
            </GlassButtonGroup>
          )}

          {isStage08Anim && (
            <GlassButtonGroup size="sm" material="clear" aria-label="Tryb podgladu animacji etapu 08">
              <GlassButtonGroupItem
                disabled={!hasRiggedCharacter}
                aria-pressed={stage08Target === 'character' && hasRiggedCharacter}
                className={stage08Target === 'character' && hasRiggedCharacter ? 'font-semibold text-sky-400' : ''}
                title={
                  hasRiggedCharacter
                    ? 'Podglad animacji nalozonej bezposrednio na wygenerowana postac (07+06)'
                    : 'Dostepne po ukonczeniu etapu 07 (Auto-Rig & Skin)'
                }
                onClick={() => {
                  if (stage08Target === 'character') return
                  savedAnimTimeRef.current = threeRef.current?.actionA?.time || 0
                  preserveCameraRef.current = true
                  setStage08Target('character')
                }}
              >
                <User /> Postac
              </GlassButtonGroupItem>
              <GlassButtonGroupSeparator />
              <GlassButtonGroupItem
                aria-pressed={stage08Target === 'mannequin' || !hasRiggedCharacter}
                className={stage08Target === 'mannequin' || !hasRiggedCharacter ? 'font-semibold text-amber-300' : ''}
                title="Podglad oryginalnego manekina HY-Motion (.fbx)"
                onClick={() => {
                  if (stage08Target === 'mannequin') return
                  savedAnimTimeRef.current = threeRef.current?.actionA?.time || 0
                  preserveCameraRef.current = true
                  setStage08Target('mannequin')
                }}
              >
                <PersonStanding /> Manekin
              </GlassButtonGroupItem>
            </GlassButtonGroup>
          )}

          {(animClips.length > 0 || (isStage08Anim && stage08Artifacts.length > 0)) && (
            <div className="flex flex-wrap items-center gap-2 rounded-full border border-white/15 bg-white/8 px-2.5 py-0.5">
              {isStage08Anim && stage08Artifacts.length > 0 ? (
                <select
                  value={stage08BindPose ? '__bind_pose__' : artifact?.url || ''}
                  onChange={(e) => {
                    const val = e.target.value
                    if (val === '__bind_pose__') {
                      setStage08BindPose(true)
                      selectClipIndex(-1)
                      return
                    }
                    setStage08BindPose(false)
                    preserveCameraRef.current = true
                    onSelectArtifactUrl?.(val)
                  }}
                  className="h-7 max-w-[200px] bg-transparent text-xs font-medium text-white outline-none"
                  aria-label="Wybierz animacje etapu 08"
                >
                  {stage08Artifacts.map((a) => (
                    <option key={a.rel_path} value={a.url} className="bg-neutral-900 text-white">
                      {a.label || a.filename}
                    </option>
                  ))}
                  {stage08Target === 'character' && hasRiggedCharacter && (
                    <option value="__bind_pose__" className="bg-neutral-900 text-white">
                      Bind Pose
                    </option>
                  )}
                </select>
              ) : (
                <select
                  value={selectedClipIdx}
                  onChange={(e) => selectClipIndex(Number(e.target.value))}
                  className="h-7 max-w-[180px] bg-transparent text-xs font-medium text-white outline-none"
                  aria-label="Wybierz animacje postaci"
                >
                  {animClips.map((c, idx) => (
                    <option key={idx} value={idx} className="bg-neutral-900 text-white">
                      {c.name} {c.duration ? `(${c.duration.toFixed(1)}s)` : ''}
                    </option>
                  ))}
                  <option value={-1} className="bg-neutral-900 text-white">
                    Bind Pose
                  </option>
                </select>
              )}
              {!stage08BindPose && selectedClipIdx >= 0 && animDuration > 0 && (
                <div className="flex items-center gap-1.5">
                  <input
                    type="range"
                    min={0}
                    max={animDuration}
                    step={0.01}
                    value={Math.min(animDuration, animTime)}
                    aria-label="OÅ› czasu animacji"
                    onChange={(e) => {
                      const val = parseFloat(e.target.value)
                      setAnimPlaying(false)
                      setAnimTime(val)
                      const t = threeRef.current
                      if (!t) return
                      if (t.actionA && t.mixerA) {
                        t.actionA.time = val
                        t.mixerA.update(0)
                      }
                      if (t.actionB && t.mixerB) {
                        t.actionB.time = val
                        t.mixerB.update(0)
                      }
                    }}
                    className="lg-timeline-range w-24"
                  />
                  <span className="font-mono-code w-[68px] text-[10.5px] text-neutral-300">
                    {animTime.toFixed(2)}/{animDuration.toFixed(1)}s
                  </span>
                </div>
              )}
              <select
                value={animSpeed}
                onChange={(e) => setAnimSpeed(Number(e.target.value) || 1.0)}
                className="h-7 bg-transparent font-mono-code text-xs text-sky-300 outline-none"
                aria-label="Predkosc animacji"
              >
                {[0.25, 0.5, 1, 1.5, 2].map((sp) => (
                  <option key={sp} value={sp} className="bg-neutral-900 text-white">
                    {sp}x
                  </option>
                ))}
              </select>
              <GlassButton
                size="sm"
                pull={false}
                material="tinted"
                className={animPlaying ? 'bg-sky-500 text-white' : 'bg-white/15 text-white'}
                icon={animPlaying ? <Pause /> : <Play />}
                onClick={() => setAnimPlaying((v) => !v)}
              >
                {animPlaying ? 'Pauza' : 'Graj'}
              </GlassButton>
            </div>
          )}
        </div>

        <span className="font-mono-code text-[11px] text-neutral-300">
          {compareMode
            ? `A: ${leftStats || compareLeftItem?.art?.filename || '-'}  |  B: ${rightStats || compareRightItem?.art?.filename || '-'}`
            : meshStats}
        </span>
      </div>
    </div>
  )
}

