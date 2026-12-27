VARYING vec4 vC;

void MAIN() {
    vec3 c = mix(vec3(0.13, 0.075, 0.06), vC.rgb * 0.28, 0.45);
    c = mix(c, vec3(0.62, 0.17, 0.03), smoothstep(0.45, 0.9, vC.a));
    FRAGCOLOR = vec4(c, 1.0);
}
