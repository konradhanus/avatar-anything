import * as THREE from 'three'

/**
 * Clean procedural Golden-Hour Outdoor Lighting & Meadow Ground environment for Avatar Anything Studio.
 * Zero external assets or proprietary game textures required — runs 100% self-contained in Three.js.
 */
export class OutdoorEnvironment {
  public readonly group = new THREE.Group()
  private sunLight: THREE.DirectionalLight
  private hemiLight: THREE.HemisphereLight
  private skyMesh: THREE.Mesh
  private groundMesh: THREE.Mesh
  private prevFog: THREE.FogBase | null = null
  private prevBg: THREE.Color | THREE.Texture | null = null

  constructor() {
    this.group.name = 'AvatarAnythingOutdoorEnv'

    // Warm Golden-Hour key sun light + cool sky bounce
    this.sunLight = new THREE.DirectionalLight(0xffe1b8, 2.6)
    this.sunLight.position.set(5.5, 7.5, 4.5)
    this.sunLight.castShadow = true
    this.sunLight.shadow.mapSize.set(1024, 1024)
    this.group.add(this.sunLight)

    this.hemiLight = new THREE.HemisphereLight(0x88b8f0, 0x3b4a34, 1.05)
    this.group.add(this.hemiLight)

    // Subtle procedural sky dome gradient
    const skyGeo = new THREE.SphereGeometry(60, 24, 16)
    const skyMat = new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: {
        topColor: { value: new THREE.Color(0x1f3c68) },
        horizonColor: { value: new THREE.Color(0xd99b6c) },
        bottomColor: { value: new THREE.Color(0x283424) },
      },
      vertexShader: `
        varying vec3 vWorldPos;
        void main() {
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform vec3 topColor;
        uniform vec3 horizonColor;
        uniform vec3 bottomColor;
        varying vec3 vWorldPos;
        void main() {
          float h = normalize(vWorldPos).y;
          vec3 col = h >= 0.0
            ? mix(horizonColor, topColor, pow(clamp(h, 0.0, 1.0), 0.55))
            : mix(horizonColor, bottomColor, clamp(-h * 4.0, 0.0, 1.0));
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    })
    this.skyMesh = new THREE.Mesh(skyGeo, skyMat)
    this.group.add(this.skyMesh)

    // Clean matte stone/meadow turntable disc
    const groundGeo = new THREE.CircleGeometry(28, 64)
    groundGeo.rotateX(-Math.PI / 2)
    const groundMat = new THREE.MeshStandardMaterial({
      color: 0x3f4c36,
      roughness: 0.92,
      metalness: 0.02,
    })
    this.groundMesh = new THREE.Mesh(groundGeo, groundMat)
    this.groundMesh.receiveShadow = true
    this.groundMesh.position.y = -0.002
    this.group.add(this.groundMesh)

    // Subtle radial plinth ring under character
    const plinthGeo = new THREE.CylinderGeometry(1.15, 1.25, 0.04, 48)
    const plinthMat = new THREE.MeshStandardMaterial({
      color: 0x50555c,
      roughness: 0.78,
      metalness: 0.12,
    })
    const plinth = new THREE.Mesh(plinthGeo, plinthMat)
    plinth.position.y = -0.022
    plinth.receiveShadow = true
    this.group.add(plinth)
  }

  public attach(scene: THREE.Scene) {
    if (!this.group.parent) {
      this.prevBg = scene.background
      this.prevFog = scene.fog
      scene.add(this.group)
    }
    scene.background = new THREE.Color(0x283850)
    scene.fog = new THREE.FogExp2(0x7c7b7d, 0.018)
  }

  public detach(scene: THREE.Scene) {
    if (this.group.parent === scene) {
      scene.remove(this.group)
    }
    scene.background = this.prevBg
    scene.fog = this.prevFog
  }

  public update(_elapsed: number) {
    // Reserved for subtle sun/wind animation
  }

  public dispose() {
    this.group.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        obj.geometry.dispose()
        if (Array.isArray(obj.material)) {
          obj.material.forEach((m) => m.dispose())
        } else {
          obj.material.dispose()
        }
      }
    })
  }
}
