import os
import random
import sys

import pygame as pg

import sound_manager

# このファイルがあるフォルダを基準に画像や音を読み込む
os.chdir(os.path.dirname(os.path.abspath(__file__)))

WIDTH = 960
HEIGHT = 640
NUM_STAGES = 5  # メンバー5人分の成長イベント数
TIME_LIMIT_SEC = 60  # 育成の制限時間（秒）
BOSS_NAME = "ラスボス"
BOSS_MP = 60  # ボスのMP（最終バランス調整で変更）

# MPごとの進化ライン（あとで数字を変えるだけで調整できる）
MP_NORMAL = 20
MP_MUSCLE = 40
MP_COMPUTER = 60

# 画像ファイルのパス（通常こうかとんだけpng、ボス１は全角の１）
CHAR_IMAGE_PATHS = {
    "赤ちゃんこうかとん": "picture/赤ちゃんこうかとん.jpg",
    "通常こうかとん": "picture/通常こうかとん.png",
    "ムキムキこうかとん": "picture/ムキムキこうかとん.jpg",
    "コンピュータこうかとん": "picture/コンピュータこうかとん.jpg",
}
BOSS_IMAGE_PATH = "picture/ボス１.jpg"

WHITE = (255, 255, 255)
BLACK = (30, 30, 30)
BG_COLOR = (235, 245, 255)
TITLE_BG_COLOR = (220, 238, 255)
BOSS_BG_COLOR = (45, 30, 60)
BLUE = (80, 150, 230)
GREEN = (80, 180, 120)
RED = (210, 80, 80)


def load_font(size: int) -> pg.font.Font:
    """
    日本語フォントを読み込む関数（高速化のため直接パスを指定）。
    引数：size（文字サイズ）
    戻り値：フォントオブジェクト
    """
    font_path = "C:/Windows/Fonts/meiryo.ttc"
    if os.path.exists(font_path):
        return pg.font.Font(font_path, size)
    return pg.font.SysFont(None, size)


def load_image_scaled(path: str, target_height: int) -> pg.Surface | None:
    """
    画像を読み込み、縦横比を保って指定の高さに拡大・縮小する関数。
    引数：path（画像ファイルパス），target_height（表示したい高さ）
    戻り値：Surface（見つからなければNone）
    """
    if not os.path.exists(path):
        return None
    img = pg.image.load(path)
    orig_w, orig_h = img.get_size()
    new_w = int(orig_w * target_height / orig_h)
    return pg.transform.scale(img, (new_w, target_height))


class Character:
    """
    育成するキャラクターのMPと成長画像・描画を管理するクラス。
    """

    def __init__(self, char_images: dict[str, pg.Surface | None]) -> None:
        """
        初期ステータスと画像辞書を設定する。
        引数：char_images（成長名→画像の辞書）
        """
        self.mp: int = 10
        self.event_count: int = 0  # 追加イベントを行った回数
        self.images = char_images

    def add_mp(self, amount: int) -> None:
        """
        MPを増減させ、進化して姿が変わったら落ブルSEを鳴らすメソッド。
        引数：amount（MPの変化量）
        戻り値：なし
        """
        old_growth = self.get_growth_name()
        self.mp += amount
        if self.mp < 0:
            self.mp = 0
        if amount > 0 and self.get_growth_name() != old_growth:
            sound_manager.play_se("ochiburu")

    def get_growth_name(self) -> str:
        """
        現在のMPに応じたキャラクターの名前を返すメソッド。
        引数：なし
        戻り値：成長段階の文字列
        """
        if self.mp >= MP_COMPUTER:
            return "コンピュータこうかとん"
        if self.mp >= MP_MUSCLE:
            return "ムキムキこうかとん"
        if self.mp >= MP_NORMAL:
            return "通常こうかとん"
        return "赤ちゃんこうかとん"

    def draw(self, screen: pg.Surface, center: tuple[int, int]) -> None:
        """
        現在のMPに対応する画像を白い枠の中に描画するメソッド。
        引数：screen（画面Surface），center（中心座標タプル）
        戻り値：なし
        """
        frame_rct = pg.Rect(0, 0, 260, 240)
        frame_rct.center = center
        pg.draw.rect(screen, WHITE, frame_rct)
        pg.draw.rect(screen, BLACK, frame_rct, 3)

        growth = self.get_growth_name()
        img = self.images.get(growth)
        if img is not None:
            img_rct = img.get_rect()
            img_rct.center = center
            screen.blit(img, img_rct)
        else:
            # 画像が見つからない場合の仮表示
            pg.draw.circle(screen, BLUE, center, 60)
            pg.draw.circle(screen, BLACK, center, 60, 3)


class Button:
    """
    マウスでクリックできるボタンのクラス。
    """

    def __init__(
        self,
        rect: tuple[int, int, int, int],
        text: str,
        color: tuple[int, int, int],
    ) -> None:
        """
        ボタンの位置・大きさ・文字・色を設定する。
        引数：rect（x, y, 幅, 高さ），text（表示文字），color（背景色タプル）
        """
        self.rct = pg.Rect(rect)
        self.text = text
        self.color = color

    def draw(self, screen: pg.Surface, font: pg.font.Font) -> None:
        """
        四角形と文字を組み合わせてボタンを描画するメソッド。
        引数：screen（画面Surface），font（フォントオブジェクト）
        戻り値：なし
        """
        pg.draw.rect(screen, self.color, self.rct)
        pg.draw.rect(screen, BLACK, self.rct, 2)
        text_img = font.render(self.text, True, WHITE)
        text_rct = text_img.get_rect()
        text_rct.center = self.rct.center
        screen.blit(text_img, text_rct)

    def is_clicked(self, pos: tuple[int, int]) -> bool:
        """
        指定座標がボタンの四角形の中にあるか判定するメソッド。
        引数：pos（クリック座標のタプル）
        戻り値：ボタン内ならTrue，外ならFalse
        """
        x, y = pos
        if self.rct.left <= x <= self.rct.right:
            if self.rct.top <= y <= self.rct.bottom:
                return True
        return False


def draw_text(
    screen: pg.Surface,
    font: pg.font.Font,
    text: str,
    pos: tuple[int, int],
    color: tuple[int, int, int],
    center: bool = False,
) -> None:
    """
    文字列を画面に描画する関数。
    引数：screen（画面Surface），font（フォント），text（文字列），
          pos（座標），color（色タプル），center（中央揃えならTrue）
    戻り値：なし
    """
    text_img = font.render(text, True, color)
    if center:
        text_rct = text_img.get_rect()
        text_rct.center = pos
        screen.blit(text_img, text_rct)
    else:
        screen.blit(text_img, pos)


def get_remaining_sec(start_ticks: int) -> int:
    """
    制限時間までの残り秒数を返す関数。
    引数：start_ticks（育成開始時のpg.time.get_ticks()の値）
    戻り値：残り秒数（0以上）
    """
    elapsed_sec = (pg.time.get_ticks() - start_ticks) // 1000
    remaining = TIME_LIMIT_SEC - elapsed_sec
    if remaining < 0:
        return 0
    return remaining


def draw_status(
    screen: pg.Surface,
    font: pg.font.Font,
    char: Character,
    remaining_sec: int,
) -> None:
    """
    画面上部に残り時間・成長段階・現在のMP・イベント回数を表示する関数。
    引数：screen（画面Surface），font（フォント），
          char（Characterインスタンス），remaining_sec（残り秒数）
    戻り値：なし
    """
    panel = pg.Rect(20, 20, WIDTH - 40, 80)
    pg.draw.rect(screen, WHITE, panel)
    pg.draw.rect(screen, BLACK, panel, 2)

    top_text = f"すがた：{char.get_growth_name()}  イベント回数：{char.event_count}回"
    stats_text = f"MP：{char.mp}"
    time_text = f"のこり {remaining_sec} 秒"
    time_color = RED if remaining_sec <= 10 else BLACK

    draw_text(screen, font, top_text, (45, 32), BLACK)
    draw_text(screen, font, stats_text, (45, 62), BLACK)
    draw_text(screen, font, time_text, (WIDTH - 220, 45), time_color)


def draw_boss_image(
    screen: pg.Surface,
    boss_img: pg.Surface | None,
    center: tuple[int, int],
) -> None:
    """
    ボス画像を白い枠の中に描画する関数。
    引数：screen（画面Surface），boss_img（ボス画像SurfaceまたはNone），center（中心座標）
    戻り値：なし
    """
    frame_rct = pg.Rect(0, 0, 260, 240)
    frame_rct.center = center
    pg.draw.rect(screen, WHITE, frame_rct)
    pg.draw.rect(screen, RED, frame_rct, 4)

    if boss_img is not None:
        img_rct = boss_img.get_rect()
        img_rct.center = center
        screen.blit(boss_img, img_rct)
    else:
        pg.draw.rect(screen, RED, (center[0] - 75, center[1] - 75, 150, 150))


def run_placeholder_event(
    screen: pg.Surface,
    clock: pg.time.Clock,
    char: Character,
    event_num: int,
    start_ticks: int,
    font_md: pg.font.Font,
    font_sm: pg.font.Font,
) -> bool:
    """
    仮の成長イベント画面を実行する関数。
    画面クリックまたはSpaceキーでイベント終了し、自動で次のイベントへ進む。
    引数：screen（画面Surface），clock（Clock），char（Character），
          event_num（イベント番号），start_ticks（開始時刻），
          font_md（中フォント），font_sm（小フォント）
    戻り値：通常終了または時間切れならTrue，ウィンドウの×が押されたらFalse
    """
    last_tick_sec = get_remaining_sec(start_ticks)
    sound_manager.play_bgm("event")

    while True:
        remaining_sec = get_remaining_sec(start_ticks)
        if remaining_sec <= 0:
            return True
        if remaining_sec <= 10 and remaining_sec != last_tick_sec:
            sound_manager.play_se("tick")
            last_tick_sec = remaining_sec

        for event in pg.event.get():
            if event.type == pg.QUIT:
                return False
            if event.type == pg.MOUSEBUTTONDOWN:
                sound_manager.play_se("radar_near")
                char.add_mp(10)
                return True
            if event.type == pg.KEYDOWN and event.key == pg.K_SPACE:
                sound_manager.play_se("radar_near")
                char.add_mp(10)
                return True

        screen.fill(BG_COLOR)
        draw_status(screen, font_sm, char, remaining_sec)
        char.draw(screen, (WIDTH // 2, 265))
        msg = f"イベント {event_num}（ここにメンバーの追加機能が入ります）"
        hint = "※ 仮動作：クリック または Spaceキー で次へ"
        draw_text(screen, font_md, msg, (WIDTH // 2, 435), BLACK, center=True)
        draw_text(screen, font_sm, hint, (WIDTH // 2, 490), BLUE, center=True)

        pg.display.update()
        clock.tick(60)


def main() -> None:
    """
    ゲーム全体の進行を管理する関数（スタート → ランダム連続イベント → 強制ラスボス）。
    引数：なし
    戻り値：なし
    """
    pg.display.set_caption("育成してラスボスを倒せ！")
    screen = pg.display.set_mode((WIDTH, HEIGHT))
    clock = pg.time.Clock()

    # 音声（SE）を最初に1回だけ読み込む
    sound_manager.init_sounds()

    font_lg = load_font(40)
    font_md = load_font(26)
    font_sm = load_font(22)

    # キャラクター画像とボス画像を最初に1回だけ読み込む
    char_images = {
        name: load_image_scaled(path, 210)
        for name, path in CHAR_IMAGE_PATHS.items()
    }
    boss_img = load_image_scaled(BOSS_IMAGE_PATH, 210)

    char = Character(char_images)
    start_ticks = 0
    state = "start"  # 現在の画面（start / playing / boss / result）
    result_text = ""

    btn_start = Button((355, 470, 250, 80), "スタート", BLUE)
    btn_fight = Button((355, 480, 250, 80), "たたかう！", RED)
    btn_retry = Button((355, 480, 250, 80), "もういちど", GREEN)

    while True:
        # プレイ中は自動でランダムな追加イベントを繰り返し、時間切れで強制ボス戦
        if state == "playing":
            if get_remaining_sec(start_ticks) <= 0:
                state = "boss"
                sound_manager.play_bgm("boss")
                sound_manager.play_se("sakibare")  # ボス戦突入で先バレ音
                continue

            event_num = random.randint(1, NUM_STAGES)
            sound_manager.play_se("warp")
            keep_running = run_placeholder_event(
                screen,
                clock,
                char,
                event_num,
                start_ticks,
                font_md,
                font_sm,
            )
            if not keep_running:
                return

            if get_remaining_sec(start_ticks) <= 0:
                state = "boss"
                sound_manager.play_bgm("boss")
                sound_manager.play_se("sakibare")
            else:
                char.event_count += 1
            continue

        for event in pg.event.get():
            if event.type == pg.QUIT:
                return

            if event.type == pg.MOUSEBUTTONDOWN:
                if state == "start":
                    if btn_start.is_clicked(event.pos):
                        start_ticks = pg.time.get_ticks()
                        state = "playing"
                        sound_manager.play_se("start")
                        sound_manager.play_bgm("main")
                elif state == "boss":
                    if btn_fight.is_clicked(event.pos):
                        if char.mp >= BOSS_MP:
                            sound_manager.play_se("impact_flash")
                            if char.get_growth_name() == "コンピュータこうかとん":
                                sound_manager.play_se("clear_high")
                            else:
                                sound_manager.play_se("clear_normal")
                            result_text = (
                                f"勝利！ {char.get_growth_name()}（MP {char.mp}）で撃破！"
                            )
                        else:
                            sound_manager.play_se("radar_far")
                            result_text = (
                                f"敗北… MP {char.mp}（ボスMP {BOSS_MP}）"
                            )
                        state = "result"
                elif state == "result":
                    if btn_retry.is_clicked(event.pos):
                        sound_manager.play_se("lock")
                        char = Character(char_images)
                        sound_manager.stop_bgm()
                        state = "start"

        if state == "start":
            screen.fill(TITLE_BG_COLOR)
            draw_text(
                screen,
                font_lg,
                "育成してラスボスを倒せ！",
                (WIDTH // 2, 130),
                BLACK,
                center=True,
            )
            char.draw(screen, (WIDTH // 2, 310))
            btn_start.draw(screen, font_md)
        elif state == "boss":
            screen.fill(BOSS_BG_COLOR)
            draw_text(
                screen,
                font_lg,
                f"{BOSS_NAME}があらわれた！",
                (WIDTH // 2, 75),
                WHITE,
                center=True,
            )
            char.draw(screen, (WIDTH // 2 - 180, 265))
            draw_text(screen, font_lg, "VS", (WIDTH // 2, 265), WHITE, center=True)
            draw_boss_image(screen, boss_img, (WIDTH // 2 + 180, 265))
            mp_text = f"じぶんのMP：{char.mp} vs {BOSS_NAME}のMP：{BOSS_MP}"
            draw_text(
                screen,
                font_md,
                mp_text,
                (WIDTH // 2, 425),
                WHITE,
                center=True,
            )
            btn_fight.draw(screen, font_md)
        elif state == "result":
            screen.fill(BOSS_BG_COLOR)
            draw_text(
                screen,
                font_lg,
                result_text,
                (WIDTH // 2, 270),
                WHITE,
                center=True,
            )
            btn_retry.draw(screen, font_md)

        pg.display.update()
        clock.tick(60)


if __name__ == "__main__":
    pg.init()
    main()
    pg.quit()
    sys.exit()
