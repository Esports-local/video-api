"""드라마 출연진 한국어 이름 표 (LoL 선수 이름 사전 players_ko 처럼 코드로만 고친다).

TMDB 는 한국 드라마도 배역 이름을 영어로 주거나 비워 두고, 단역 배우 이름도 영어인 경우가 있다.
{TMDB 작품 id: {TMDB 배우 id: (배우 한국어 이름 또는 None, 배역 한국어 이름 또는 None)}}. None 이면 TMDB 값 그대로.
출연진을 불러올 때(cast.load_cast) Cast.actor·role 에 덮어쓴다. 주석은 TMDB 원래 값.
"""

NAMES_KO: dict[int, dict[int, tuple[str | None, str | None]]] = {
    # 100일의 거짓말 (tvN 2026). 출처: 한국어 위키백과 등장인물 (2026-11-30 확인)
    293607: {
        140335: (None, "이가경 / 금서희"),              # 김유정 | Lee Ga-kyung / Keum Seo-hee
        1473841: (None, "김태웅 / 사토 히데오"),        # 진영 | Kim Tae-ung / Hideo Sato
        232599: (None, "유소란"),                       # 김현주 | Yoo So-ran
        1346897: (None, "유필립"),                      # 이무생 | Yoo Philip
        1989290: (None, "사토 신이치"),                 # 진선규 | Shinichi Sato
        1737904: (None, "류관실 / 야나기"),             # 서정연 | Ryu Gwan-sil / Yanagi
        6531072: ("오오이 키코", "사토 하나코"),        # Kiko Oi | Hanako Sato
        2623773: (None, "김명남"),                      # 박정연 | Kim Myeong-nam
        4776019: (None, "이영복"),                      # 이선 | Lee Young-bok
        115904: (None, "한철룡"),                       # 김인권 | Han Cheol-ryong
        3895270: (None, "장정엽"),                      # 이도군 | Jang Jeong-yeop
        2067054: (None, "김치건"),                      # 전석찬 | Chi-geon
        6467772: (None, "황규영"),                      # 고세빈 | Hwang Gyu-young
        2463467: (None, "후쿠다"),                      # 김중희 | Fukuda
        3311106: (None, "스즈키"),                      # 김도현 | Suzuki
        2148832: ("코우리 유카", "야마다"),             # 向里祐香 | Yamada
        3715923: (None, "이노마"),                      # 홍사빈 | Lee No-ma
        6526230: ("김라희", "방꽃님"),                  # Kim Ra-hee | Bang Kkot-nim
        2872513: (None, "마문막"),                      # 이석 | Ma Mun-mak
        2122175: (None, "임금옥"),                      # 이노아 | Im Geum-ok
        141857: (None, "곽운학"),                       # 최덕문 | Kwak Woon-Hak
        1334539: (None, "김조이"),                      # 양조아 | Kim Jo-yi
        125734: (None, "김승억"),                       # 이기영 | Kim Seung-eok
        2894929: (None, "미타라이"),                    # 고한민 | (비어 있음)
        6531098: ("전융법", "송전"),                    # Jeon Yung-beob | (비어 있음)
        6531103: ("강하은", None),                      # Kang Ha-eun | (위키백과에도 배역 없음)
        6531114: ("최지우", None),                      # Choi Ji-woo | (위키백과에도 배역 없음)
        5817920: (None, "김태웅 / 사토 히데오 (아역)"),  # 박후 | Young Kim Tae-woong / Sato Hideo
        6531141: (None, "경찰 1"),                      # Shin Dong-ho | Police 1 (위키백과에 없음, 배우 이름 그대로)
        5921777: ("한시아", "이가경 / 금서희 (아역)"),  # Han Si-a | Young Lee Ga-kyeong / Geum Seo-hee
        6531169: ("차태린", "이가경 / 금서희 (아역)"),  # Chae Tae-rin | Young Lee Ga-kyeong / Geum Seo-hee
        79572: (None, "금석중"),                        # 감우성 | Keum Seok-Jung
        1375944: (None, "박세환"),                      # 김동영 | Park Se-Hwan
        1500616: (None, "김 씨 (전당포 주인)"),         # 최대훈 | Pawnbroker
        6575933: ("박유하", "금서희"),                  # Park Yoo-ha | Geum Seo-hee
    },
}


def korean(show_id: int | None, person: dict) -> dict:
    """TMDB 출연진 한 명 {tmdb_person_id, actor, role, …} → 표에 있으면 한국어 이름으로 바꾼 사본."""
    actor, role = NAMES_KO.get(show_id or 0, {}).get(person["tmdb_person_id"], (None, None))
    return {**person, "actor": actor or person["actor"], "role": role or person["role"]}
