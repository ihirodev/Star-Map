import moderngl
import numpy as np
import pygame

VERTEX_SHADER = """
#version 330
in vec2 in_pos;
in vec2 in_uv;
out vec2 v_uv;
void main() {
    v_uv = in_uv;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330
uniform sampler2D u_tex;
uniform vec2 u_resolution;
uniform float u_time;
uniform float u_curvature;
uniform float u_bloom;
in vec2 v_uv;
out vec4 fragColor;

vec2 curve_uv(vec2 uv) {
    vec2 centered = uv * 2.0 - 1.0;
    vec2 offset = centered.yx / vec2(u_curvature, u_curvature);
    centered = centered + centered * offset * offset;
    return centered * 0.5 + 0.5;
}

void main() {
    vec2 uv = curve_uv(v_uv);
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    vec3 base = texture(u_tex, uv).rgb;

    // Cross-tap phosphor bloom around bright lines/text
    vec2 texel = 1.0 / u_resolution;
    vec3 glow = vec3(0.0);
    float weights[4] = float[](0.35, 0.25, 0.25, 0.15);
    vec2 offsets[4] = vec2[](
        vec2(2.0, 0.0), vec2(-2.0, 0.0),
        vec2(0.0, 2.0), vec2(0.0, -2.0)
    );
    for (int i = 0; i < 4; i++) {
        vec2 s_uv = uv + offsets[i] * texel * 2.0;
        if (s_uv.x >= 0.0 && s_uv.x <= 1.0 && s_uv.y >= 0.0 && s_uv.y <= 1.0) {
            glow += texture(u_tex, s_uv).rgb * weights[i];
        }
    }

    // Subtle scanlines + corner vignette
    float scan = 0.86 + 0.14 * sin(uv.y * u_resolution.y * 3.14159);
    vec2 vig_uv = uv * (1.0 - uv.yx);
    float vig = pow(max(vig_uv.x * vig_uv.y * 16.0, 0.0), 0.22);

    float flicker = 1.0 + 0.012 * sin(u_time * 47.0);
    vec3 col = (base * scan + glow * u_bloom) * vig * flicker;
    fragColor = vec4(col, 1.0);
}
"""


class CRTShaderPass:
    def __init__(self, width: int, height: int, curvature: float = 4.8, bloom: float = 0.55):
        self.width = width
        self.height = height
        self.curvature = curvature
        self.bloom = bloom

        self.ctx = moderngl.create_context()
        self.prog = self.ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=FRAGMENT_SHADER)

        # Fullscreen quad: x, y, u, v (flip v so Pygame top-down matches GL)
        verts = np.array([
            -1.0, -1.0, 0.0, 1.0,
             1.0, -1.0, 1.0, 1.0,
            -1.0,  1.0, 0.0, 0.0,
            -1.0,  1.0, 0.0, 0.0,
             1.0, -1.0, 1.0, 1.0,
             1.0,  1.0, 1.0, 0.0,
        ], dtype="f4")

        self.vbo = self.ctx.buffer(verts.tobytes())
        self.vao = self.ctx.vertex_array(self.prog, [(self.vbo, "2f 2f", "in_pos", "in_uv")])

        self.texture = self.ctx.texture((width, height), 3)
        self.texture.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.prog["u_tex"].value = 0
        self.prog["u_resolution"].value = (float(width), float(height))

    def render(self, surface: pygame.Surface, time_sec: float):
        # Match Pygame's RGB buffer layout directly
        rgb_bytes = pygame.image.tobytes(surface, "RGB")
        self.texture.write(rgb_bytes)

        self.ctx.clear(0.0, 0.0, 0.0, 1.0)
        self.texture.use(location=0)
        self.prog["u_time"].value = time_sec
        self.prog["u_curvature"].value = self.curvature
        self.prog["u_bloom"].value = self.bloom
        self.vao.render(moderngl.TRIANGLES)
        pygame.display.flip()