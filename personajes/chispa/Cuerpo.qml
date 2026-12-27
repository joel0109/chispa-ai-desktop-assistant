import QtQuick
import QtQuick3D
import Forja

// Cuerpo de Chispa. Contrato: quien lo usa fija estado, skin, nivel y mira, y llama paso(dt).
// Unidades: 300 = ancho de la ventana. A es la mano izquierda de la pantalla (martillo); B, la derecha.
Item {
    id: r
    property string estado: "quieta"       // quieta, escucha, piensa, escanea, trabaja, habla, exito, error, absorbe, duerme
    property string skin: Catalogo.inicial
    property real nivel: 0                 // micrófono o voz, 0..1
    property vector2d mira: Qt.vector2d(0, 0)
    property real carga: 0                 // CPU del equipo, 0..1
    property real bateria: 1
    property real avance: -1               // cronómetro, 0..1; -1 sin cronómetro
    property bool cerca: false             // cursor encima
    property string gestoActual: ""
    property real t: 0
    readonly property color luz: s.luz
    readonly property bool vivo: gestoActual !== "" || (estado !== "quieta" && estado !== "duerme") || cerca || _movido > 0
    property real _movido: 0
    property var suelto: ({ vx: 0, vy: 0 })
    readonly property var s: Catalogo.skins[skin] || Catalogo.skins[Catalogo.inicial]
    function vec(h) { const c = Qt.color(h); return Qt.vector3d(c.r, c.g, c.b) }
    readonly property vector3d b1: vec(s.brasa[0])
    readonly property vector3d b2: vec(s.brasa[1])
    readonly property vector3d b3: vec(s.brasa[2])

    // ---- poses ----
    // ax ay az / bx by bz: blanco de cada mano en ejes del torso; am, bm: puño; ma, mb: giro de la mano
    // sen: sentado; ov: ovillo; mart: martillo; mx, mz: giro del martillo; cg: cejas (+ enojo, - pena); or: orejas caídas
    readonly property var base: ({
        y: 0, rol: 0, cab: 0, gir: 0, hx: 0, hy: 0, hz: 0, hom: 0,
        ax: -50, ay: 22, az: 20, am: 1, ma: 0, bx: 49, by: 14, bz: 8, bm: .3, mb: 0,
        sen: 0, ov: 0, mart: 1, mx: 8, mz: 34, gol: 0,
        cy: 0, cg: 9, or: 0, abre: 1, sonrisa: .8, enojo: .06, pena: 0, boca: 0, feliz: 0, rubor: 0,
        llama: 1, energia: 1, calor: 0, ondas: 0, cono: 0, nube: 0, vapor: 0, holo: 0, estrellas: 0, mirar: 1
    })
    readonly property var poses: ({
        quieta: {},
        escucha: { sen: 1, mart: 0, cab: 7, hx: 2, hz: 9, ax: -45, ay: 70, az: 16, am: .15, bx: 24, by: 10, bz: 27, bm: .5, abre: 1.1, cy: 2, cg: -9, or: -14, ondas: 1, sonrisa: .9, llama: 1.05 },
        piensa: { sen: 1, mart: 0, hx: -5, hy: 12, hz: -8, ax: -10, ay: 16, az: 30, am: .6, bx: 13, by: 58, bz: 31, bm: .75, abre: .92, cy: 2, cg: -20, sonrisa: -.35, nube: 1, mirar: .3 },
        escanea: { cab: 4, ax: -50, ay: 16, az: 12, bx: 50, by: 50, bz: 24, bm: 0, abre: .74, enojo: .5, cg: 3, cono: 1, sonrisa: .2, mirar: .4 },
        trabaja: { cab: 6, hx: 8, gir: -8, bx: 38, by: 16, bz: 22, bm: .8, abre: .86, enojo: .45, cg: 3, sonrisa: .4, gol: 1, calor: .25, mirar: .15, llama: 1.1 },
        habla: { bx: 48, by: 46, bz: 20, bm: 0, boca: .5, cy: 1.5, sonrisa: .9 },
        exito: { ax: -61, ay: 57, az: 16, mz: 22, mx: 0, bx: 56, by: 34, bz: 8, bm: 0, hx: -7, hz: 5, sonrisa: 1.1, boca: .9, feliz: 1, cg: -9, cy: 3, estrellas: 1, calor: .3, llama: 1.15, or: -8 },
        error: { sen: 1, mart: 0, hom: -3, cab: 5, hx: 11, hz: 6, ax: -11, ay: 53, az: 36, am: .7, bx: 15, by: 12, bz: 28, bm: .5, abre: .88, pena: 1, cy: 1, cg: -47, or: 26, rubor: 1, vapor: 1, sonrisa: 0, energia: .6, llama: .45, mirar: .35 },
        absorbe: { ax: -61, ay: 57, az: 18, mz: 24, mx: 0, bx: 61, by: 58, bz: 18, bm: 0, hx: -8, abre: 1.18, cy: 4, boca: .75, sonrisa: .8, calor: .4, energia: 1.2, llama: 1.2 },
        duerme: { ov: 1, sen: 1, mart: 0, abre: 0, sonrisa: .5, or: 18, cg: -14, energia: .35, calor: -.55, llama: .5, mirar: 0 }
    })
    readonly property var gestos: ({
        saluda: { s: 2.3, p: { bx: 61, by: 60, bz: 20, bm: 0, hz: -6, sonrisa: 1, boca: .55, cy: 2 } },
        curioso: { s: 2.0, p: { hx: 5, hz: 13, hy: -8, abre: 1.14, cy: 3, or: -12 } },
        revisa: { s: 3.8, p: { bx: 44, by: 34, bz: 26, bm: .1, hx: 8, hy: 20, hz: -4, holo: 1, abre: .84, mirar: 0 } },
        guino: { s: 1.1, p: { hz: -8, sonrisa: 1, boca: .3 } },
        estira: { s: 2.4, p: { ax: -61, ay: 60, az: 10, mz: 24, mx: 0, bx: 60, by: 62, bz: 10, bm: 0, hx: -11, abre: .1, boca: .85, sonrisa: .2 } },
        rebota: { s: .5, p: { sonrisa: 1, abre: 1.1, boca: .3, cy: 3 } }
    })
    property var act: Object.assign({}, base)
    property var vel: ({})
    property real tGesto: 0
    property real parpadeo: 0
    property real sigParpadeo: 2
    property real sigGesto: 9
    property real tEstado: 0
    property real salto: 0
    property real cargaS: 0
    property real faseP: 0
    property real faseG: 0
    property real golpe: 1
    property real cierreGuino: 0
    property real giroAro: 0

    onEstadoChanged: {
        tEstado = 0; faseG = 0
        if (estado !== "quieta") gestoActual = ""; else sigGesto = t + 7 + Math.random() * 9
        if (estado === "exito") chispa(0, -50)
    }
    function gesto(n) { gestoActual = n; tGesto = 0 }
    function arrastrar(vx, vy) { suelto = { vx: vx, vy: vy }; _movido = 1.2 }      // velocidad de la ventana en px/s
    function chispa(x, y) { golpe = 0; mEfectos.semilla = Math.random() * 50; mEfectos.impacto = Qt.vector2d(x, y) }

    function paso(dt) {
        dt = Math.min(dt, .1); t += dt; tEstado += dt
        _movido = Math.max(0, _movido - dt)
        const o = Object.assign({}, base, poses[estado] || {})
        const quieto = estado === "quieta", dorm = estado === "duerme"
        if (gestoActual !== "") {
            tGesto += dt
            const g = gestos[gestoActual]
            if (tGesto > g.s) gestoActual = ""
            else Object.assign(o, g.p)
        } else if (quieto && t > sigGesto) {
            const l = ["saluda", "curioso", "revisa", "guino", "curioso", "revisa", "estira"]
            gesto(l[Math.floor(Math.random() * l.length)]); sigGesto = t + 11 + Math.random() * 16
        }
        if (cerca && quieto && gestoActual === "") { o.sonrisa = 1; o.boca = .25; o.cy = 2; o.or = -8 }
        // capas de movimiento sobre la pose
        const w = dorm ? .75 : 1.55, S = Math.sin
        o.hy += mira.x * 24 * o.mirar; o.hx += mira.y * 13 * o.mirar; o.gir += mira.x * 7 * o.mirar
        o.ay += S(t * w + .6) * .9; o.by += S(t * w + .9) * .9; o.hx += S(t * w - .5) * .8
        if (gestoActual === "saluda") { o.bx += S(tGesto * 10) * 8; o.mb = S(tGesto * 10) * 18 }
        if (estado === "piensa") { o.hz += S(t * 1.3) * 3; o.hy += S(t * .8) * 4; o.by += S(t * 2.2) * 1.2 }
        else if (estado === "escanea") { o.hy += S(t * 2.1) * 12; o.by += S(t * 2.1) * 4 }
        else if (estado === "habla") {
            o.by += S(t * 3.1) * 9 + nivel * 10; o.bx += S(t * 2.3) * 5; o.mb = S(t * 3.1) * 14
            o.hx += -nivel * 5 + S(t * 2.7) * 2; o.hz += S(t * 1.7) * 4; o.boca = .06 + nivel * .95; o.cy += nivel * 3
        } else if (estado === "escucha") { o.hz += S(t * 1.1) * 2; o.abre += nivel * .1; o.cy += nivel * 3; o.or -= nivel * 10 }
        else if (estado === "error") o.hy += S(t * 1.2) * 4
        salto = estado === "exito" ? Math.max(0, S(Math.min(tEstado, .95) / .95 * Math.PI)) * 15 + Math.abs(S(tEstado * 4)) * (tEstado > .95 ? 3 : 0) : 0
        // inercia al arrastrar: el cuerpo se queda atrás
        if (_movido > 0) {
            const k = Math.min(1, _movido), L = (a, m) => Math.max(-m, Math.min(m, a))
            o.rol += L(suelto.vx * .016, 20) * k; o.hz += L(suelto.vx * .008, 10) * k
            o.cab += L(suelto.vy * .009, 11) * k
            o.or += L(-suelto.vy * .02, 24) * k
            suelto = { vx: suelto.vx * Math.exp(-dt * 7), vy: suelto.vy * Math.exp(-dt * 7) }
        }
        // resortes: rápidos en la cara, con algo de rebote en el cuerpo
        const n = Math.max(1, Math.ceil(dt / .012)), h = dt / n
        for (const q in o) {
            const cara = q === "abre" || q === "boca" || q === "sonrisa" || q === "feliz", seco = cara || q === "ov" || q === "sen" || q === "mart"
            const k = q === "ov" ? 40 : cara ? 420 : 105, c = 2 * Math.sqrt(k) * (seco ? .97 : .62)
            let xx = act[q], vv = vel[q] || 0
            for (let i = 0; i < n; i++) { vv += (k * (o[q] - xx) - c * vv) * h; xx += vv * h }
            act[q] = xx; vel[q] = vv
        }
        // parpadeo
        if (t > sigParpadeo) { parpadeo = 1; sigParpadeo = t + (Math.random() < .2 ? .28 : 2.2 + Math.random() * 3.8) }
        parpadeo = Math.max(0, parpadeo - dt / .17)
        const pp = 1 - S(Math.PI * Math.min(1, parpadeo)) * (dorm ? 0 : 1)
        cierreGuino += ((gestoActual === "guino" && tGesto > .2 && tGesto < .85 ? 1 : 0) - cierreGuino) * Math.min(1, dt * 22)
        aplicar(dt, pp)
    }

    // Brazo de dos huesos: hombro S, blanco T, codo hacia P. Los huesos cuelgan hacia -y.
    readonly property real l1: 19
    readonly property real l2: 17
    function giroA(x, y, z) {                // cuaternión que lleva (0,-1,0) a la dirección dada
        const w = 1 - y
        if (w < .002) return Qt.quaternion(0, 1, 0, 0)
        const m = Math.sqrt(z * z + w * w + x * x)
        return Qt.quaternion(w / m, -z / m, 0, x / m)
    }
    function brazo(hueso, ante, sx, sy, sz, tx, ty, tz, px, py, pz) {
        let ux = tx - sx, uy = ty - sy, uz = tz - sz
        const L = Math.max(.01, Math.hypot(ux, uy, uz)), d = Math.max(8, Math.min(L, l1 + l2 - .4))
        ux /= L; uy /= L; uz /= L
        const a = (l1 * l1 - l2 * l2 + d * d) / (2 * d), h = Math.sqrt(Math.max(0, l1 * l1 - a * a)), q = px * ux + py * uy + pz * uz
        px -= q * ux; py -= q * uy; pz -= q * uz
        const m = Math.max(.01, Math.hypot(px, py, pz))
        const ex = ux * a + px / m * h, ey = uy * a + py / m * h, ez = uz * a + pz / m * h
        const fx = (ux * d - ex) / l2, fy = (uy * d - ey) / l2, fz = (uz * d - ez) / l2
        hueso.position = Qt.vector3d(sx, sy, sz); hueso.rotation = giroA(ex / l1, ey / l1, ez / l1)
        ante.position = Qt.vector3d(sx + ex, sy + ey, sz + ez); ante.rotation = giroA(fx, fy, fz)
        return Qt.vector3d(sx + ex + fx * 21, sy + ey + fy * 21, sz + ez + fz * 21)      // centro del puño
    }

    function aplicar(dt, pp) {
        const e = Qt.vector3d, p = act, S = Math.sin, c1 = x => Math.max(0, Math.min(1, x))
        const dorm = estado === "duerme", sen = p.sen, ov = c1(p.ov)
        const w = dorm ? .75 : 1.55, resp = S(t * w)
        flota.position = e(0, -52 + resp * 2.2, 0)
        flota.eulerRotation = e(0, S(t * .41) * 2.2, S(t * w * .53) * .7 + p.rol * .25)
        const enc = 1 + resp * .012
        cuerpo.y = p.y + salto + 28 - 17 * sen
        tor.eulerRotation = e(p.cab * (1 - ov), p.gir * (1 - ov), p.rol * .75 * (1 - ov))
        const ec = Math.max(.001, 1 - ov)
        ropa.scale = e(ec / Math.sqrt(enc), ec * enc, ec / Math.sqrt(enc)); ropa.visible = ov < .97; piernas.visible = ov < .97
        bola.visible = ov > .03; bola.scale = e(ov, ov * (1 + resp * .025), ov)
        faldon.eulerRotation.x = -66 * sen
        const abre = 13 * sen
        for (const [q, l] of [[pA, -1], [pB, 1]]) {
            q.position = e(l * (13 + 3 * sen), 0, 4 * sen); q.scale = e(ec, ec * (1.17 - .17 * sen), ec)
            q.eulerRotation = e(-78 * sen + S(t * 1.3 + l) * 2 * sen - salto * (l > 0 ? 1.6 : -.9), l * abre, l * salto * .5)
        }
        // cabeza: sobre el cuello o acostada a la izquierda del ovillo
        const pe = Qt.vector3d(0, 57 * enc + p.hom * .5, 1), ac = Qt.vector3d(-19, -6 + resp * .7, 9), ce = 1 - .15 * ov
        cabeza.position = e(pe.x + (ac.x - pe.x) * ov, pe.y + (ac.y - pe.y) * ov, pe.z + (ac.z - pe.z) * ov)
        cabeza.eulerRotation = e(p.hx + 10 * ov, p.hy - 8 * ov, p.hz + 17 * ov); cabeza.scale = e(ce, ce, ce)
        const tic = Math.max(0, S(t * .9) - .93) * 90 * S(t * 34)
        oA.eulerRotation = e(0, -35, p.or + tic); oB.eulerRotation = e(0, 35, -p.or)
        const cejaPeq = 1 - .24 * Math.max(ov, c1(p.feliz))
        cA.scale = e(cejaPeq, cejaPeq, cejaPeq); cB.scale = e(cejaPeq, cejaPeq, cejaPeq)
        cA.position = e(-21, 60 + p.cy - 2 * (1 - cejaPeq), 34 - 3 * (1 - cejaPeq)); cB.position = e(21, 60 + p.cy - 2 * (1 - cejaPeq), 34 - 3 * (1 - cejaPeq))
        cA.eulerRotation = e(-10, -22, -p.cg); cB.eulerRotation = e(-10, 22, p.cg)
        cola.eulerRotation.z = S(t * (cerca || estado === "exito" ? 13 : 2.1)) * (cerca || estado === "exito" ? 13 : 6)
        // golpes de martillo
        let ax = p.ax, ay = p.ay, az = p.az, mx = p.mx, mz = p.mz
        if (estado === "trabaja") {
            const antes = faseG; faseG = (faseG + dt / .74) % 1
            if (antes < .62 && faseG >= .62 && tEstado > .4) chispa(-48, -50)       // cara izquierda del yunque
        }
        if (p.gol > .01) {
            const f = faseG, b = f < .48 ? 1 - Math.pow(1 - f / .48, 2) : f < .62 ? 1 - Math.pow((f - .48) / .14, 2) : f < .74 ? .12 * S((f - .62) / .12 * Math.PI) : 0, g = p.gol
            const M = (a, x, y) => a + (x + (y - x) * b - a) * g
            ax = M(ax, -35, -61); ay = M(ay, 17, 58); az = M(az, 27, 16); mx = M(mx, 0, -10); mz = M(mz, 158, 20)
        }
        const hy = 46 + p.hom
        const m = brazo(brA, anA, -27, hy, 1, ax, ay, az, -.8, -.5, -.6)
        brazo(brB, anB, 27, hy, 1, p.bx, p.by, p.bz, .8, -.7, -.5)
        mA.cierre = c1(p.am); mB.cierre = c1(p.bm); mB.eulerRotation.z = p.mb
        const em = c1(p.mart); marti.visible = em > .03
        marti.position = m; marti.scale = e(em, em, em); marti.eulerRotation = e(mx, 0, mz)
        holo.visible = p.holo > .03; mHolo.fuerza = Math.max(0, p.holo)
        // materiales
        cargaS += (carga - cargaS) * Math.min(1, dt * 2)
        faseP += dt * (2.0 + cargaS * 7)
        const pul = .5 + .5 * S(faseP), en = Math.max(0, p.energia), voz = estado === "escucha" || estado === "habla" ? nivel : 0
        golpe = Math.min(1, golpe + dt / .55)
        const gp = golpe < 1 ? Math.pow(1 - golpe, 2) : 0
        for (const x of [mPiel, mPlaca, mYunque, mMazo]) { x.pulso = pul; x.energia = Math.min(1.3, en + voz * .3) }
        mBase.pulso = pul; mBase.calorExtra = p.calor + cargaS * .35 + gp * .5 - (1 - bateria) * .35
        mYunque.calorExtra = p.calor * .6 + cargaS * .3 + gp * .6; mMazo.calorExtra = Math.max(0, p.calor) + gp * .5
        mPlaca.calorExtra = voz * .3
        mCara.pulso = pul; mCara.mira = Qt.vector2d(mira.x * p.mirar + (estado === "piensa" ? .55 : 0), -mira.y * p.mirar + (estado === "piensa" ? .6 : 0))
        mCara.abreIzq = Math.max(0, p.abre * pp); mCara.abreDer = Math.max(0, p.abre * pp * (1 - cierreGuino))
        for (const q of ["feliz", "pena", "enojo", "rubor", "boca"]) mCara[q] = c1(p[q])
        mCara.sonrisa = p.sonrisa
        const T = t % 1000
        mLlama.tiempo = T; mLlama.fuerza = Math.max(.1, p.llama * (1 + voz * .25 + gp * .15)); mHolo.tiempo = T
        const f = mEfectos, q = vista.mapFrom3DScene(cabeza.mapPositionToScene(e(0, 38, 4)))
        f.foco = Qt.vector2d(q.x / Math.max(1, r.width) * 300 - 150, 150 - q.y / Math.max(1, r.height) * 300)
        f.tiempo = T; f.energia = Math.max(0, en * (.35 + .65 * bateria)); f.golpe = golpe; f.ondas = c1(p.ondas); f.nivel = nivel
        f.cono = c1(p.cono); f.cono_ang = -.25 + S(t * 2.1) * .42; f.nube = c1(p.nube); f.vapor = c1(p.vapor); f.estrellas = Math.max(0, p.estrellas)
        giroAro = (giroAro + dt * .3) % 1000
    }

    View3D {
        id: vista
        anchors.fill: parent
        environment: SceneEnvironment {
            backgroundMode: SceneEnvironment.Transparent
            clearColor: "transparent"
            antialiasingMode: SceneEnvironment.SSAA
            antialiasingQuality: SceneEnvironment.VeryHigh
            tonemapMode: SceneEnvironment.TonemapModeNone
        }
        camera: cam
        PerspectiveCamera {
            id: cam
            position: Qt.vector3d(0, 148.5, 887.6); eulerRotation.x: -9.5; fieldOfView: 18.92; clipNear: 300; clipFar: 1500
            Model {
                source: "#Rectangle"; z: -620; scale: Qt.vector3d(2.0667, 2.0667, 1)
                materials: Etereo {
                    id: mEfectos
                    property real tiempo: 0; property real energia: 1; property real golpe: 1; property real semilla: 0; property vector2d impacto: Qt.vector2d(0, 0)
                    property real ondas: 0; property real nivel: 0; property vector2d foco: Qt.vector2d(0, 0); property real cono: 0; property real cono_ang: 0
                    property real nube: 0; property real vapor: 0; property real estrellas: 0
                    fragmentShader: "sombras/efectos.frag"
                }
            }
        }

        component Brasa: CustomMaterial {
            property vector3d brasa1: r.b1; property vector3d brasa2: r.b2; property vector3d brasa3: r.b3
            shadingMode: CustomMaterial.Unshaded
        }
        component Pintura: Brasa {
            property real pulso: 0; property real calorExtra: 0; property real energia: 1; property vector4d runa: Qt.vector4d(0, 0, 1, 0)
            vertexShader: "sombras/pieza.vert"; fragmentShader: "sombras/pieza.frag"
        }
        component Tinta: CustomMaterial {
            property real grosor: .95
            shadingMode: CustomMaterial.Unshaded; cullMode: Material.FrontFaceCulling
            vertexShader: "sombras/contorno.vert"; fragmentShader: "sombras/contorno.frag"
        }
        component Etereo: Brasa {
            property color luz: r.luz
            vertexShader: "sombras/plano.vert"
            sourceBlend: CustomMaterial.One; destinationBlend: CustomMaterial.OneMinusSrcAlpha
            cullMode: Material.NoCulling; depthDrawMode: Material.NeverDepthDraw
        }
        Pintura { id: mPiel }
        Pintura { id: mPielE; pulso: mPiel.pulso; cullMode: Material.FrontFaceCulling }
        Pintura { id: mBase }
        Pintura { id: mPlaca; runa: Qt.vector4d(0, 0, 8.5, r.s.emblema ? 2 : 0) }
        Pintura { id: mYunque; runa: Qt.vector4d(-4, -30, 13, r.s.emblema ? 1 : 0) }
        Pintura { id: mMazo; runa: Qt.vector4d(0, 0, 6.5, r.s.emblema ? 1 : 0) }
        Tinta { id: mTinta }
        Tinta { id: mTintaE; cullMode: Material.BackFaceCulling }
        Tinta { id: mTintaCeja; grosor: .45 }
        Tinta { id: mTintaCejaE; grosor: .45; cullMode: Material.BackFaceCulling }
        Brasa {
            id: mCara
            property vector3d zona: r.vec(r.s.cara.zona); property vector3d hocico: r.vec(r.s.cara.hocico)
            property vector3d iris1: r.vec(r.s.cara.iris[0]); property vector3d iris2: r.vec(r.s.cara.iris[1]); property vector3d iris3: r.vec(r.s.cara.iris[2]); property vector3d iris4: r.vec(r.s.cara.iris[3])
            property real pulso: 0; property vector2d mira: Qt.vector2d(0, 0); property real abreIzq: 1; property real abreDer: 1
            property real feliz: 0; property real pena: 0; property real enojo: 0; property real rubor: 0; property real sonrisa: 0; property real boca: 0
            vertexShader: "sombras/pieza.vert"; fragmentShader: "sombras/cara.frag"
        }

        // pieza pintada con su trazo de tinta; «espejo» para las piezas reflejadas con scale.x = -1
        component P: Node {
            id: pz
            property string p; property var m: mPiel; property bool espejo: false
            PiezaForja { id: g; nombre: pz.p; skin: r.skin }
            Model { geometry: g; materials: [pz.espejo && pz.m === mPiel ? mPielE : pz.m] }
            Model { geometry: g; materials: [pz.p === "ceja" ? (pz.espejo ? mTintaCejaE : mTintaCeja) : (pz.espejo ? mTintaE : mTinta)] }
        }
        component Mano: Node {
            id: mano
            property real cierre: 0; property real lado: 1
            P { p: "palma" }
            Repeater3D {
                model: 3
                Node {
                    x: (index - 1) * 4.3; y: -9 + Math.abs(index - 1) * .8; z: 1
                    eulerRotation: Qt.vector3d(-mano.cierre * 105, 0, (index - 1) * 14 * (1 - mano.cierre))
                    P { p: "dedo" }
                }
            }
            Node {
                x: -5.5 * mano.lado; y: -4; z: 2
                eulerRotation: Qt.vector3d(-30 - 40 * mano.cierre, 0, -52 * mano.lado * (1 - .5 * mano.cierre))
                P { p: "dedo"; scale: Qt.vector3d(1.05, .9, 1.05) }
            }
        }

        Node {
            id: flota
            scale: Qt.vector3d(.93, .93, .93)
            P { p: "yunque"; m: mYunque }
            P { p: "roca"; m: mBase; y: -59 }
            Node {
                id: bola; visible: false
                P { p: "ovillo"; x: 4; scale: Qt.vector3d(1.12, 1.12, 1.05) }
                Mano { position: Qt.vector3d(-43, 5, 21); eulerRotation: Qt.vector3d(-84, 24, 0); cierre: .25; lado: -1; scale: Qt.vector3d(1.15, 1.15, 1.15) }
                Mano { position: Qt.vector3d(-14, 5, 24); eulerRotation: Qt.vector3d(-84, -14, 0); cierre: .25; lado: 1; scale: Qt.vector3d(1.15, 1.15, 1.15) }
            }
            Node {
                id: cuerpo
                Node { id: piernas
                    Node { id: pA; P { p: "pierna" } }
                    Node { id: pB; P { p: "pierna" } }
                }
                Node {
                    id: tor
                    Node {
                        id: ropa
                        P { p: "torso" } P { p: "peto" } P { p: "broche" } P { p: "cinto" }
                        Node { id: faldon; y: 9; P { p: "faldon" } }
                        P { p: "placa"; m: mPlaca; position: Qt.vector3d(0, 23, 26); eulerRotation.x: -6 }
                        Node { id: cola; position: Qt.vector3d(14, 7, -20); P { p: "cola" } }
                        Node { id: brA; P { p: "brazo" } }
                        Node { id: anA; P { p: "antebrazo" } Mano { id: mA; y: -15; lado: -1 } }
                        Node { id: brB; P { p: "brazo" } }
                        Node { id: anB; P { p: "antebrazo" } Mano { id: mB; y: -15; lado: 1 } }
                        Node {
                            id: marti
                            P { p: "mango" }
                            Node { id: mazoN; y: 36; P { p: "mazo"; m: mMazo } }
                        }
                        Model {
                            id: holo
                            visible: false; source: "#Rectangle"; position: Qt.vector3d(66, 58, 40); eulerRotation: Qt.vector3d(-6, -14, 0); scale: Qt.vector3d(.46, .36, 1)
                            materials: Etereo { id: mHolo; luz: "#73e6ff"; property real tiempo: 0; property real fuerza: 0; vertexShader: "sombras/plano.vert"; fragmentShader: "sombras/holo.frag" }
                        }
                    }
                    Node {
                        id: cabeza
                        P { p: "cabeza"; m: mCara }
                        P { p: "nariz"; position: Qt.vector3d(0, 36, 48) }
                        P { p: "cuerno"; position: Qt.vector3d(0, 38, 4) }
                        P { p: "cuerno"; position: Qt.vector3d(0, 38, 4); scale: Qt.vector3d(-1, 1, 1); espejo: true }
                        Node { id: oB; position: Qt.vector3d(44, 46, 25); P { p: "oreja" } }
                        Node { id: oA; position: Qt.vector3d(-44, 46, 25); P { p: "oreja"; scale: Qt.vector3d(-1, 1, 1); espejo: true } }
                        Node { id: cB; P { p: "ceja" } }
                        Node { id: cA; P { p: "ceja"; scale: Qt.vector3d(-1, 1, 1); espejo: true } }
                        Model {
                            source: "#Rectangle"; position: Qt.vector3d(0, 91, 31); scale: Qt.vector3d(.46, .50, 1)
                            materials: Etereo { id: mLlama; property real tiempo: 0; property real fuerza: 1; fragmentShader: "sombras/llama.frag" }
                        }
                    }
                }
            }
        }
        Model {
            visible: r.avance >= 0
            source: "#Rectangle"; y: -58; eulerRotation.x: -74; scale: Qt.vector3d(2.7, 2.7, 1)
            materials: Etereo { property real giro: r.giroAro; property real fuerza: 0; property real avance: r.avance; vertexShader: "sombras/plano.vert"; fragmentShader: "sombras/aro.frag" }
        }
    }

    Repeater {
        model: r.estado === "duerme" ? 3 : 0
        Text {
            required property int index
            readonly property real f: (r.t * .22 + index / 3) % 1
            text: "z"; font.family: "Segoe UI Variable Display"; font.weight: Font.DemiBold; font.pixelSize: (13 + 15 * f) * r.width / 300
            color: "#8fe6ff"; style: Text.Outline; styleColor: "#88103040"
            opacity: Math.sin(Math.PI * f) * .95
            x: r.width * (.60 + .12 * f) + Math.sin(f * 7) * 4; y: r.height * (.32 - .20 * f)
        }
    }
}
