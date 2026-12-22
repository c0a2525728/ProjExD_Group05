import math
import os
import random
import sys
from typing import Any

import pygame as pg

import sound_manager

# このファイルがあるフォルダを基準に画像や音を読み込む
os.chdir(os.path.dirname(os.path.abspath(__file__)))

WIDTH = 960
HEIGHT = 640
TIME_LIMIT_SEC = 60  # 育成全体の制限時間（sample.pyと統一）

# 使用する画像のパス
KOKATON_IMAGE_PATH = "picture/通常こうかとん.png"

# お昼寝チャレンジの時間設定（秒）
TARGET_SEC = 5.00           # 目標のお昼寝時間（ちょうど5.00秒）
HIDE_SEC = 2.00             # この秒数以降は時計を「?.??」に隠す
OCHIBURU_SEC = 3.50         # 落ちブル目覚まし救済が発動するタイミング
MAX_COUNT_SEC = 7.50        # 起こし忘れ時の強制タイムアップ
INTRO_DURATION = 0.75       # 開始タイトルの表示時間
TAME_DURATION = 0.35        # 起こした直後の無音タメ時間
REVIVAL_DELAY = 0.65        # ハズレ表示から復活演出までの待ち時間
RESULT_DURATION_WIN = 2.60  # 大当たり時はインフラ音が最後まで鳴るよう長めに表示
RESULT_DURATION_LOSE = 1.50  # 通常成功・ハズレ時の表示時間

# 演出の発生確率
OCHIBURU_PROB = 0.40  # 先バレ・落ちブル救済の発生確率（40%）
REVIVAL_PROB = 0.50   # ハズレ時の復活大当たり発生確率（50%）

# 判定の誤差しきい値（秒）とMP増減
PERFECT_TOL = 0.20  # ±0.20秒以内：最高のお昼寝（大当たり）
GOOD_TOL = 0.50     # ±0.50秒以内：スッキリ起床（成功）
MP_JACKPOT = 30     # 大当たり・復活大当たり時のMP増加量
MP_SUCCESS = 15     # 通常成功時のMP増加量
MP_MISS = -15       # ハズレ（寝不足・寝坊）時のMP減少量

# 画面描画で使う色定義
WHITE = (255, 255, 255)
BLACK = (16, 18, 30)
NIGHT_BG = (15, 20, 44)
GOLD = (250, 204, 21)
RED = (239, 68, 68)
GREEN = (74, 222, 128)
CYAN = (56, 189, 248)
PINK = (244, 114, 182)
STAR_COLOR = (226, 232, 255)


def load_font(size: int) -> pg.font.Font:
    """
    日本語フォントを読み込む関数。
    引数：size（文字サイズ）
    戻り値：フォントオブジェクト
    """
    font_path = "C:/Windows/Fonts/meiryo.ttc"
    if os.path.exists(font_path):
        return pg.font.Font(font_path, size)
    return pg.font.SysFont(None, size)


def load_kokaton_image(target_height: int = 175) -> pg.Surface | None:
    """
    通常こうかとん画像を読み込み、縦横比を保ってリサイズする関数。
    引数：target_height（基準の高さピクセル）
    戻り値：Surface（画像が見つからない場合はNone）
    """
    if not os.path.exists(KOKATON_IMAGE_PATH):
        return None
    img = pg.image.load(KOKATON_IMAGE_PATH).convert_alpha()
    orig_w, orig_h = img.get_size()
    new_w = int(orig_w * target_height / orig_h)
    return pg.transform.smoothscale(img, (new_w, target_height))


def get_rainbow_color(hue_deg: float) -> tuple[int, int, int]:
    """
    色相（0〜360度）から鮮やかな虹色のRGBタプルを作成する関数。
    引数：hue_deg（色相角度）
    戻り値：(R, G, B)の整数タプル
    """
    color = pg.Color(0)
    color.hsva = (hue_deg % 360.0, 90.0, 100.0, 100.0)
    return (color.r, color.g, color.b)


def draw_centered_text(
    screen: pg.Surface,
    font: pg.font.Font,
    text: str,
    center: tuple[int, int],
    color: tuple[int, int, int],
    shadow: bool = True,
) -> None:
    """
    影付きの中央揃えテキストを描画する関数。
    引数：screen（描画先Surface），font（フォント），text（文字列），
          center（中心座標），color（文字色），shadow（影を付けるならTrue）
    戻り値：なし
    """
    if shadow:
        shadow_img = font.render(text, True, (0, 0, 0))
        shadow_rct = shadow_img.get_rect(center=(center[0] + 3, center[1] + 3))
        screen.blit(shadow_img, shadow_rct)
    text_img = font.render(text, True, color)
    text_rct = text_img.get_rect(center=center)
    screen.blit(text_img, text_rct)


class Particle:
    """
    大当たり・成功・救済演出時に飛び散る光のパーティクルを管理するクラス。
    """

    def __init__(
        self,
        pos: tuple[float, float],
        color: tuple[int, int, int],
        speed: float = 300.0,
    ) -> None:
        """
        パーティクルの初期位置・速度・寿命を設定する。
        引数：pos（発生座標），color（色タプル），speed（初速の基準値）
        """
        angle = random.uniform(0.0, math.tau)
        spd = speed * random.uniform(0.35, 1.15)
        self.x: float = pos[0]
        self.y: float = pos[1]
        self.vx: float = math.cos(angle) * spd
        self.vy: float = math.sin(angle) * spd - 70.0
        self.size: int = random.randint(4, 9)
        self.color: tuple[int, int, int] = color
        self.max_life: float = random.uniform(0.5, 1.1)
        self.life: float = self.max_life

    def update(self, dt: float) -> bool:
        """
        パーティクルの位置と残り寿命を更新するメソッド。
        引数：dt（経過時間・秒）
        戻り値：生存中ならTrue，消滅したらFalse
        """
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 450.0 * dt  # 重力で下方向へ加速
        self.life -= dt
        return self.life > 0.0

    def draw(self, screen: pg.Surface) -> None:
        """
        パーティクルを円として描画するメソッド。
        引数：screen（描画先Surface）
        戻り値：なし
        """
        ratio = max(0.0, self.life / self.max_life)
        radius = max(1, int(self.size * ratio))
        pg.draw.circle(screen, self.color, (int(self.x), int(self.y)), radius)


class SleepBubble:
    """
    お昼寝中のこうかとんから浮かび上がる「Zzz」エフェクトを管理するクラス。
    """

    def __init__(self, start_pos: tuple[float, float]) -> None:
        """
        Zzz文字の初期位置と上昇速度を設定する。
        引数：start_pos（発生座標）
        """
        self.x: float = start_pos[0] + random.uniform(-15.0, 15.0)
        self.y: float = start_pos[1]
        self.vx: float = random.uniform(18.0, 40.0)
        self.vy: float = random.uniform(-75.0, -45.0)
        self.text: str = random.choice(["Z", "z", "Zzz"])
        self.max_life: float = 1.2
        self.life: float = self.max_life

    def update(self, dt: float) -> bool:
        """
        Zzz文字を右上へゆらゆら上昇させるメソッド。
        引数：dt（経過時間・秒）
        戻り値：表示中ならTrue，消滅したらFalse
        """
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        return self.life > 0.0

    def draw(self, screen: pg.Surface, font: pg.font.Font) -> None:
        """
        Zzz文字をフェードアウトさせながら描画するメソッド。
        引数：screen（描画先Surface），font（フォント）
        戻り値：なし
        """
        alpha = int(255 * max(0.0, self.life / self.max_life))
        img = font.render(self.text, True, CYAN)
        img.set_alpha(alpha)
        screen.blit(img, (int(self.x), int(self.y)))


class RainbowRays:
    """
    背景に回転する集中線・虹色光線を描画するエフェクトクラス。
    """

    def __init__(self) -> None:
        """
        光線の回転角度を初期化する。
        引数：なし
        """
        self.angle: float = 0.0

    def update(self, dt: float, speed: float = 1.6) -> None:
        """
        光線の回転角度を進めるメソッド。
        引数：dt（経過時間・秒），speed（回転速度・ラジアン/秒）
        戻り値：なし
        """
        self.angle += speed * dt

    def draw(
        self,
        screen: pg.Surface,
        center: tuple[int, int],
        radius: int,
        color: tuple[int, int, int] | None,
        ray_count: int = 18,
        alpha: int = 90,
        time_sec: float = 0.0,
    ) -> None:
        """
        放射状の光線を描画するメソッド（color=Noneで虹色）。
        引数：screen（描画先Surface），center（中心座標），radius（光線の長さ），
              color（色またはNoneで虹），ray_count（本数），
              alpha（不透明度），time_sec（虹色変化用の経過時刻）
        戻り値：なし
        """
        ray_surf = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
        cx, cy = center
        half_w = math.pi / (ray_count * 2.2)

        for i in range(ray_count):
            ang = self.angle + (math.tau * i / ray_count)
            rgb = (
                get_rainbow_color((i * 360.0 / ray_count) + time_sec * 240.0)
                if color is None
                else color
            )
            p1 = (cx, cy)
            p2 = (
                cx + int(math.cos(ang - half_w) * radius),
                cy + int(math.sin(ang - half_w) * radius),
            )
            p3 = (
                cx + int(math.cos(ang + half_w) * radius),
                cy + int(math.sin(ang + half_w) * radius),
            )
            pg.draw.polygon(ray_surf, (*rgb, alpha), [p1, p2, p3])

        screen.blit(ray_surf, (0, 0))


class PowerNapGame:
    """
    「こうかとんのお昼寝パワーナップ（ちょうど5秒止め）」を管理するクラス。
    2.0秒で時計が隠れ、40%の落ちブル救済や50%の復活インフラ演出でMPが増減する。
    """

    def __init__(
        self,
        screen: pg.Surface,
        clock: pg.time.Clock,
        char: Any,
        start_ticks: int,
        font_md: pg.font.Font,
        font_sm: pg.font.Font,
    ) -> None:
        """
        ミニゲームの描画対象・キャラクター情報・各種演出フラグを初期化する。
        引数：screen（画面Surface），clock（Clock），char（Characterインスタンス），
              start_ticks（育成開始時刻），font_md（中フォント），font_sm（小フォント）
        """
        self.screen: pg.Surface = screen
        self.clock: pg.time.Clock = clock
        self.char: Any = char
        self.start_ticks: int = start_ticks
        self.font_xl: pg.font.Font = load_font(68)
        self.font_lg: pg.font.Font = load_font(38)
        self.font_md: pg.font.Font = font_md
        self.font_sm: pg.font.Font = font_sm

        self.kokaton_img: pg.Surface | None = load_kokaton_image(175)
        self.rays: RainbowRays = RainbowRays()
        self.particles: list[Particle] = []
        self.zzz_bubbles: list[SleepBubble] = []
        self.zzz_spawn_timer: float = 0.0

        # 夜空の星（x座標, y座標, 半径）
        self.stars: list[tuple[int, int, int]] = [
            (
                random.randint(20, WIDTH - 20),
                random.randint(80, HEIGHT - 80),
                random.randint(1, 3),
            )
            for _ in range(36)
        ]

        # ゲーム進行状態（intro / counting / tame / revival_wait / result）
        self.phase: str = "intro"
        self.phase_timer: float = 0.0
        self.anim_time: float = 0.0
        self.measured_sec: float = 0.0
        self.stopped_sec: float = 0.0
        self.diff_sec: float = 0.0
        self.outcome: str = ""  # jackpot / success / miss / revival
        self.result_duration: float = RESULT_DURATION_LOSE

        # 40%の確率で3.5秒時点で落ちブル＋先バレ救済を発動
        self.will_ochiburu: bool = random.random() < OCHIBURU_PROB
        self.ochiburu_active: bool = False

        # シェイク・フラッシュ演出用変数
        self.shake_time: float = 0.0
        self.shake_amp: int = 0
        self.flash_alpha: float = 0.0
        self.flash_color: tuple[int, int, int] = WHITE

    def _get_remaining_sec(self) -> int:
        """
        育成全体の残り秒数を計算する内部メソッド。
        引数：なし
        戻り値：残り秒数（0以上）
        """
        elapsed_sec = (pg.time.get_ticks() - self.start_ticks) // 1000
        return max(0, TIME_LIMIT_SEC - elapsed_sec)

    def _trigger_shake(self, amp: int, duration: float) -> None:
        """
        画面振動を発生させるメソッド。
        引数：amp（揺れ幅ピクセル），duration（継続時間・秒）
        戻り値：なし
        """
        self.shake_amp = max(self.shake_amp, amp)
        self.shake_time = max(self.shake_time, duration)

    def _trigger_flash(
        self,
        color: tuple[int, int, int],
        alpha: float = 240.0,
    ) -> None:
        """
        全画面フラッシュを発生させるメソッド。
        引数：color（フラッシュ色），alpha（不透明度0〜255）
        戻り値：なし
        """
        self.flash_color = color
        self.flash_alpha = max(self.flash_alpha, alpha)

    def _spawn_particles(
        self,
        center: tuple[float, float],
        count: int,
        colors: list[tuple[int, int, int]],
        speed: float = 340.0,
    ) -> None:
        """
        パーティクルを指定数まとめて生成するメソッド。
        引数：center（中心座標），count（個数），colors（色候補），speed（初速）
        戻り値：なし
        """
        for _ in range(count):
            self.particles.append(Particle(center, random.choice(colors), speed))

    def _wake_up(self) -> None:
        """
        プレイヤーがこうかとんを起こしたときの処理を行い、タメ演出へ移行するメソッド。
        引数：なし
        戻り値：なし
        """
        self.stopped_sec = self.measured_sec
        self.diff_sec = self.stopped_sec - TARGET_SEC
        self.phase = "tame"
        self.phase_timer = 0.0
        sound_manager.play_se("lock")

    def _resolve_result(self) -> None:
        """
        誤差に応じて大当たり・成功・復活・ハズレを判定し、SEとMPを反映するメソッド。
        引数：なし
        戻り値：なし
        """
        abs_diff = abs(self.diff_sec)

        if abs_diff <= PERFECT_TOL:
            self.outcome = "jackpot"
            self.phase = "result"
            self.phase_timer = 0.0
            self.result_duration = RESULT_DURATION_WIN
            self.char.add_mp(MP_JACKPOT)
            sound_manager.play_se("impact_flash")
            self._trigger_shake(16, 0.55)
            self._trigger_flash(WHITE, 255.0)
            self._spawn_particles(
                (WIDTH // 2, HEIGHT // 2),
                80,
                [GOLD, PINK, CYAN, GREEN, WHITE],
                420.0,
            )
        elif abs_diff <= GOOD_TOL:
            self.outcome = "success"
            self.phase = "result"
            self.phase_timer = 0.0
            self.result_duration = RESULT_DURATION_LOSE
            self.char.add_mp(MP_SUCCESS)
            sound_manager.play_se("clear_normal")
            self._trigger_flash(GOLD, 130.0)
            self._spawn_particles(
                (WIDTH // 2, HEIGHT // 2),
                35,
                [GOLD, GREEN, WHITE],
                300.0,
            )
        elif random.random() < REVIVAL_PROB:
            # ハズレ時の50%で「奇跡の二度寝成功」復活演出へ移行
            self.outcome = "revival"
            self.phase = "revival_wait"
            self.phase_timer = 0.0
            sound_manager.play_se("radar_far")
            self._trigger_shake(5, 0.2)
        else:
            self.outcome = "miss"
            self.phase = "result"
            self.phase_timer = 0.0
            self.result_duration = RESULT_DURATION_LOSE
            self.char.add_mp(MP_MISS)
            sound_manager.play_se("radar_far")
            self._trigger_shake(7, 0.25)

    def _trigger_revival(self) -> None:
        """
        ハズレ画面を割って復活大当たり（インフラ付き）に切り替えるメソッド。
        引数：なし
        戻り値：なし
        """
        self.phase = "result"
        self.phase_timer = 0.0
        self.result_duration = RESULT_DURATION_WIN
        self.char.add_mp(MP_JACKPOT)
        sound_manager.play_se("impact_flash")
        self._trigger_shake(18, 0.6)
        self._trigger_flash(WHITE, 255.0)
        self._spawn_particles(
            (WIDTH // 2, HEIGHT // 2),
            90,
            [GOLD, PINK, CYAN, GREEN, WHITE],
            460.0,
        )

    def _draw_kokaton(
        self,
        surface: pg.Surface,
        center: tuple[int, int],
        scale: float,
        angle: float = 0.0,
        dim: bool = False,
    ) -> None:
        """
        通常こうかとん画像を拡大・回転して描画するメソッド。
        引数：surface（描画先Surface），center（中心座標），
              scale（拡大率），angle（回転角・度），dim（ハズレ時の暗転）
        戻り値：なし
        """
        if self.kokaton_img is None:
            pg.draw.circle(surface, GOLD, center, int(60 * scale))
            return

        transformed = pg.transform.rotozoom(self.kokaton_img, angle, scale)
        if dim:
            dark = pg.Surface(transformed.get_size(), pg.SRCALPHA)
            dark.fill((95, 95, 130, 255))
            transformed.blit(dark, (0, 0), special_flags=pg.BLEND_RGBA_MULT)

        rct = transformed.get_rect(center=center)
        surface.blit(transformed, rct)

    def _draw_hud(self, surface: pg.Surface, remaining_sec: int) -> None:
        """
        画面上部に現在のMPと全体の残り時間を表示するメソッド。
        引数：surface（描画先Surface），remaining_sec（全体の残り秒数）
        戻り値：なし
        """
        bar = pg.Surface((WIDTH - 40, 52), pg.SRCALPHA)
        bar.fill((15, 20, 40, 200))
        surface.blit(bar, (20, 14))
        pg.draw.rect(surface, (90, 110, 160), (20, 14, WIDTH - 40, 52), 2)

        info_text = f"すがた：{self.char.get_growth_name()}   MP：{self.char.mp}"
        time_text = f"のこり {remaining_sec} 秒"
        time_col = RED if remaining_sec <= 10 else WHITE

        surface.blit(self.font_sm.render(info_text, True, WHITE), (40, 26))
        surface.blit(self.font_sm.render(time_text, True, time_col), (WIDTH - 200, 26))

    def _draw_timer_box(
        self,
        surface: pg.Surface,
        text: str,
        color: tuple[int, int, int],
        border_color: tuple[int, int, int],
    ) -> None:
        """
        目覚まし時計風のタイマー枠を画面中央下に描画するメソッド。
        引数：surface（描画先Surface），text（表示文字），
              color（文字色），border_color（枠色）
        戻り値：なし
        """
        box = pg.Rect(0, 0, 420, 108)
        box.center = (WIDTH // 2, 465)
        pg.draw.rect(surface, (10, 14, 28), box, border_radius=16)
        pg.draw.rect(surface, border_color, box, 4, border_radius=16)
        draw_centered_text(surface, self.font_xl, text, box.center, color)

    def _draw_scene(self, remaining_sec: int) -> None:
        """
        現在のフェーズに応じて画面全体を描画するメソッド。
        引数：remaining_sec（全体の残り秒数）
        戻り値：なし
        """
        canvas = pg.Surface((WIDTH, HEIGHT))
        kx, ky = WIDTH // 2, 265

        # 1. 背景と夜空の星・集中線
        if self.phase == "tame":
            canvas.fill((5, 5, 10))
        elif self.phase == "result" and self.outcome in ("jackpot", "revival"):
            bg_rgb = get_rainbow_color(self.anim_time * 220.0)
            canvas.fill((bg_rgb[0] // 4, bg_rgb[1] // 4, bg_rgb[2] // 4))
            self.rays.draw(canvas, (kx, ky), 660, None, 20, 95, self.anim_time)
        elif self.phase == "counting" and self.ochiburu_active:
            canvas.fill((55, 14, 26))
            self.rays.draw(canvas, (kx, ky), 620, GOLD, 16, 80, self.anim_time)
        else:
            canvas.fill(NIGHT_BG)
            for sx, sy, sr in self.stars:
                pg.draw.circle(canvas, STAR_COLOR, (sx, sy), sr)

        # 2. フェーズごとのメイン演出
        if self.phase == "intro":
            self._draw_kokaton(canvas, (kx, ky), 1.05)
            draw_centered_text(
                canvas,
                self.font_lg,
                f"お昼寝タイム！ ちょうど {TARGET_SEC:.2f} 秒で起こせ！",
                (WIDTH // 2, 125),
                GOLD,
            )
            self._draw_timer_box(canvas, "0.00 秒", WHITE, CYAN)

        elif self.phase == "counting":
            # 呼吸するようにゆったり揺れるお昼寝モーション
            breath = 1.0 + math.sin(self.measured_sec * math.pi * 2.0) * 0.05
            tilt = math.sin(self.measured_sec * math.pi) * 6.0
            self._draw_kokaton(canvas, (kx, ky), breath, tilt)

            for zb in self.zzz_bubbles:
                zb.draw(canvas, self.font_md)

            if self.ochiburu_active:
                draw_centered_text(
                    canvas,
                    self.font_lg,
                    "落ちブル目覚まし発動！！ 時計が丸見え！！",
                    (WIDTH // 2, 125),
                    GOLD,
                )
                self._draw_timer_box(canvas, f"{self.measured_sec:.2f} 秒", GOLD, GOLD)
            elif self.measured_sec < HIDE_SEC:
                draw_centered_text(
                    canvas,
                    self.font_lg,
                    f"すやすや… {TARGET_SEC:.2f} 秒で起こそう！",
                    (WIDTH // 2, 125),
                    WHITE,
                )
                self._draw_timer_box(canvas, f"{self.measured_sec:.2f} 秒", CYAN, CYAN)
            else:
                draw_centered_text(
                    canvas,
                    self.font_lg,
                    "時計が消えた！ 心の中で数えて起こせ！！",
                    (WIDTH // 2, 125),
                    PINK,
                )
                self._draw_timer_box(canvas, "?.?? 秒", RED, RED)

            draw_centered_text(
                canvas,
                self.font_md,
                "SPACEキー または クリック で起こす！",
                (WIDTH // 2, HEIGHT - 52),
                WHITE,
            )

        elif self.phase == "tame":
            draw_centered_text(canvas, self.font_lg, "……", (WIDTH // 2, HEIGHT // 2), WHITE)

        elif self.phase == "revival_wait":
            self._draw_kokaton(canvas, (kx, ky), 0.95, -14.0, dim=True)
            draw_centered_text(canvas, self.font_lg, "寝坊した…？", (WIDTH // 2, 125), RED)
            self._draw_timer_box(canvas, f"{self.stopped_sec:.2f} 秒", RED, RED)
            # 復活直前にひび割れ線を描画
            if self.phase_timer > REVIVAL_DELAY - 0.22:
                pg.draw.line(canvas, WHITE, (kx - 170, ky - 110), (kx, ky + 40), 4)
                pg.draw.line(canvas, WHITE, (kx, ky + 40), (kx + 180, ky + 150), 4)
                pg.draw.line(canvas, WHITE, (kx + 150, ky - 120), (kx, ky + 40), 3)
                pg.draw.line(canvas, WHITE, (kx, ky + 40), (kx - 160, ky + 160), 3)

        elif self.phase == "result":
            sign = "+" if self.diff_sec >= 0 else ""
            diff_text = f"誤差 {sign}{self.diff_sec:.2f} 秒"

            if self.outcome in ("jackpot", "revival"):
                k_scale = 1.38 + math.sin(self.anim_time * 12.0) * 0.1
                k_angle = math.sin(self.anim_time * 9.0) * 14.0
                self._draw_kokaton(canvas, (kx, ky), k_scale, k_angle)
                title = (
                    "奇跡の二度寝成功！！ 復活大当たり！！"
                    if self.outcome == "revival"
                    else "最高のお昼寝！！ 覚醒大当たり！！"
                )
                draw_centered_text(canvas, self.font_lg, title, (WIDTH // 2, 120), GOLD)
                self._draw_timer_box(canvas, f"{self.stopped_sec:.2f} 秒", GOLD, GOLD)
                draw_centered_text(
                    canvas,
                    self.font_md,
                    f"{diff_text}   →   MP +{MP_JACKPOT} 獲得！！",
                    (WIDTH // 2, HEIGHT - 52),
                    GREEN,
                )
            elif self.outcome == "success":
                self._draw_kokaton(
                    canvas,
                    (kx, ky),
                    1.2,
                    math.sin(self.anim_time * 6.0) * 6.0,
                )
                draw_centered_text(canvas, self.font_lg, "スッキリ目覚めた！", (WIDTH // 2, 120), GREEN)
                self._draw_timer_box(canvas, f"{self.stopped_sec:.2f} 秒", GREEN, GREEN)
                draw_centered_text(
                    canvas,
                    self.font_md,
                    f"{diff_text}   →   MP +{MP_SUCCESS} 獲得",
                    (WIDTH // 2, HEIGHT - 52),
                    GOLD,
                )
            else:
                self._draw_kokaton(canvas, (kx, ky), 0.95, -15.0, dim=True)
                miss_title = (
                    "早すぎ… まだ眠い（寝不足）"
                    if self.diff_sec < 0
                    else "遅すぎ… 寝坊した（だるい）"
                )
                draw_centered_text(canvas, self.font_lg, miss_title, (WIDTH // 2, 120), RED)
                self._draw_timer_box(canvas, f"{self.stopped_sec:.2f} 秒", RED, RED)
                draw_centered_text(
                    canvas,
                    self.font_md,
                    f"{diff_text}   →   MP {MP_MISS} 減少",
                    (WIDTH // 2, HEIGHT - 52),
                    RED,
                )

        # 3. パーティクル描画
        for pt in self.particles:
            pt.draw(canvas)

        # 4. 上部ステータス
        if self.phase != "tame":
            self._draw_hud(canvas, remaining_sec)

        # 5. 全画面フラッシュ（インフラ・落ちブル演出）
        if self.flash_alpha > 1.0:
            flash_surf = pg.Surface((WIDTH, HEIGHT), pg.SRCALPHA)
            flash_surf.fill((*self.flash_color, int(min(255, self.flash_alpha))))
            canvas.blit(flash_surf, (0, 0))

        # 6. 画面シェイク適用
        ox, oy = 0, 0
        if self.shake_time > 0.0:
            ox = random.randint(-self.shake_amp, self.shake_amp)
            oy = random.randint(-self.shake_amp, self.shake_amp)
        self.screen.fill(BLACK)
        self.screen.blit(canvas, (ox, oy))

    def run(self) -> bool:
        """
        お昼寝パワーナップミニゲームのメインループを実行するメソッド。
        引数：なし
        戻り値：通常終了または時間切れならTrue，ウィンドウの×が押されたらFalse
        """
        last_tick_sec = self._get_remaining_sec()
        sound_manager.play_se("start")

        while True:
            dt = self.clock.tick(60) / 1000.0
            remaining_sec = self._get_remaining_sec()
            if remaining_sec <= 0:
                return True
            if remaining_sec <= 10 and remaining_sec != last_tick_sec:
                sound_manager.play_se("tick")
                last_tick_sec = remaining_sec

            for event in pg.event.get():
                if event.type == pg.QUIT:
                    return False
                if self.phase == "counting":
                    if event.type == pg.MOUSEBUTTONDOWN:
                        self._wake_up()
                    elif event.type == pg.KEYDOWN and event.key == pg.K_SPACE:
                        self._wake_up()

            # アニメーションとエフェクト更新
            self.anim_time += dt
            self.phase_timer += dt
            self.rays.update(dt, 1.8)
            if self.shake_time > 0.0:
                self.shake_time = max(0.0, self.shake_time - dt)
                if self.shake_time == 0.0:
                    self.shake_amp = 0
            if self.flash_alpha > 0.0:
                self.flash_alpha = max(0.0, self.flash_alpha - 420.0 * dt)
            self.particles = [p for p in self.particles if p.update(dt)]
            self.zzz_bubbles = [z for z in self.zzz_bubbles if z.update(dt)]

            # フェーズ遷移
            if self.phase == "intro":
                if self.phase_timer >= INTRO_DURATION:
                    self.phase = "counting"
                    self.phase_timer = 0.0
                    self.measured_sec = 0.0
            elif self.phase == "counting":
                self.measured_sec += dt
                self.zzz_spawn_timer += dt
                if self.zzz_spawn_timer >= 0.4:
                    self.zzz_spawn_timer = 0.0
                    self.zzz_bubbles.append(SleepBubble((WIDTH // 2 + 55, 200)))

                # 3.5秒時点で40%の落ちブル＋先バレ救済を発動
                if (
                    self.will_ochiburu
                    and not self.ochiburu_active
                    and self.measured_sec >= OCHIBURU_SEC
                ):
                    self.ochiburu_active = True
                    sound_manager.play_se("ochiburu")
                    sound_manager.play_se("sakibare")
                    self._trigger_shake(12, 0.55)
                    self._trigger_flash(GOLD, 160.0)
                    self._spawn_particles(
                        (WIDTH // 2, 265),
                        35,
                        [GOLD, WHITE, PINK],
                        300.0,
                    )
                if self.measured_sec >= MAX_COUNT_SEC:
                    self._wake_up()
            elif self.phase == "tame":
                if self.phase_timer >= TAME_DURATION:
                    self._resolve_result()
            elif self.phase == "revival_wait":
                if self.phase_timer >= REVIVAL_DELAY:
                    self._trigger_revival()
            elif self.phase == "result":
                if self.phase_timer >= self.result_duration:
                    return True

            self._draw_scene(remaining_sec)
            pg.display.update()


def run_minigame3(
    screen: pg.Surface,
    clock: pg.time.Clock,
    char: Any,
    start_ticks: int,
    font_md: pg.font.Font,
    font_sm: pg.font.Font,
) -> bool:
    """
    sample.pyから呼び出すためのイベント関数（minigame3：お昼寝パワーナップ）。
    引数：screen（画面Surface），clock（Clock），char（Character），
          start_ticks（育成開始時刻），font_md（中フォント），font_sm（小フォント）
    戻り値：通常終了または時間切れならTrue，ウィンドウの×が押されたらFalse
    """
    game = PowerNapGame(screen, clock, char, start_ticks, font_md, font_sm)
    return game.run()


if __name__ == "__main__":
    # 単体テスト用（python minigame3.py でそのまま動作確認可能）
    class _DummyChar:
        """単体テスト用の仮キャラクタークラス。"""

        def __init__(self) -> None:
            self.mp = 20

        def add_mp(self, amount: int) -> None:
            self.mp = max(0, self.mp + amount)

        def get_growth_name(self) -> str:
            return "通常こうかとん"

    pg.init()
    test_screen = pg.display.set_mode((WIDTH, HEIGHT))
    pg.display.set_caption("minigame3 単体テスト：こうかとんのお昼寝パワーナップ")
    test_clock = pg.time.Clock()
    sound_manager.init_sounds(se_volume=0.9)
    dummy_char = _DummyChar()
    run_minigame3(
        test_screen,
        test_clock,
        dummy_char,
        pg.time.get_ticks(),
        load_font(26),
        load_font(22),
    )
    pg.quit()
    sys.exit()