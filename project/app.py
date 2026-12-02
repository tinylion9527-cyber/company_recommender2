from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="학과·학점 기반 국내 기업 추천기",
    page_icon="🎯",
    layout="wide",
)

DATA_PATH = Path(__file__).parent / "data" / "companies.csv"


@st.cache_data
def load_companies(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    df["avg_gpa"] = pd.to_numeric(df["avg_gpa"], errors="coerce")
    df["min_gpa_guide"] = pd.to_numeric(df["min_gpa_guide"], errors="coerce")
    df["avg_toeic"] = pd.to_numeric(df["avg_toeic"], errors="coerce")
    df["intern_ratio"] = pd.to_numeric(df["intern_ratio"], errors="coerce")
    return df


def map_department_to_track(dept_input: str) -> str:
    text = dept_input.strip().lower()
    if not text:
        return "전공무관"

    eng_keywords = [
        "컴퓨터", "소프트웨어", "ai", "인공지능", "데이터", "전자", "전기",
        "기계", "화학", "신소재", "재료", "산업공학", "토목", "건축", "생명",
        "바이오", "수학", "물리", "통계", "공대", "이공", "반도체", "로봇"
    ]
    biz_keywords = [
        "경영", "경제", "회계", "무역", "금융", "세무", "상경", "재무", "글로벌비즈니스"
    ]
    hum_keywords = [
        "국문", "영문", "영어", "일어", "중어", "사학", "철학", "심리", "사회",
        "정치", "외교", "행정", "미디어", "신문방송", "광고", "홍보", "인문", "사회과학"
    ]

    if any(k in text for k in eng_keywords):
        return "이공계"
    if any(k in text for k in biz_keywords):
        return "상경계"
    if any(k in text for k in hum_keywords):
        return "인문사회"
    return "전공무관"


def calculate_match_score(
    row: pd.Series,
    user_gpa: float,
    user_track: str,
    user_toeic: int,
    has_cert_or_intern: bool,
) -> tuple[float, str, str]:
    tracks = [t.strip() for t in str(row["preferred_tracks"]).split(",")]

    # 1) 전공 계열 적합도 (최대 35점)
    if user_track in tracks:
        track_score = 35.0
        track_note = f"선호 계열({user_track}) 일치"
    elif "전공무관" in tracks:
        track_score = 28.0
        track_note = "전공무관 지원 가능"
    else:
        track_score = 12.0
        track_note = f"주력 계열({', '.join(tracks)})과 차이 있음"

    # 2) 학점 경쟁력 (최대 40점)
    gpa_diff = user_gpa - float(row["avg_gpa"])
    if gpa_diff >= 0.2:
        gpa_score = 40.0
    elif gpa_diff >= 0.0:
        gpa_score = 34.0
    elif gpa_diff >= -0.25:
        gpa_score = 26.0
    elif user_gpa >= float(row["min_gpa_guide"]):
        gpa_score = 18.0
    else:
        gpa_score = 8.0

    # 3) 어학 점수 경쟁력 (최대 15점)
    toeic_diff = user_toeic - int(row["avg_toeic"])
    if toeic_diff >= 50:
        toeic_score = 15.0
    elif toeic_diff >= 0:
        toeic_score = 12.0
    elif toeic_diff >= -60:
        toeic_score = 8.0
    else:
        toeic_score = 4.0

    # 4) 직무 경험/자격 가산 (최대 10점)
    extra_score = 10.0 if has_cert_or_intern else 4.0

    total = round(min(100.0, track_score + gpa_score + toeic_score + extra_score), 1)

    if total >= 78:
        tier = "안정 지원"
    elif total >= 60:
        tier = "적정·소신 지원"
    else:
        tier = "도전·역량 보완"

    return total, tier, track_note


def main() -> None:
    st.title("🎯 학과·학점 기반 국내 기업 추천 시뮬레이터")
    st.caption(
        "입력한 학과 계열과 학점(및 선택 스펙)을 공개 채용 통계 기반 기업 데이터와 비교해 "
        "분야별 추천 기업과 스펙 전략 인사이트를 제공합니다."
    )

    if not DATA_PATH.exists():
        st.error(f"데이터 파일을 찾을 수 없습니다: `{DATA_PATH}`")
        st.stop()

    df = load_companies(DATA_PATH)

    # 세션 상태에 사용자 스펙 저장 (다른 페이지에서도 활용 가능)
    if "user_profile" not in st.session_state:
        st.session_state.user_profile = {
            "dept_text": "컴퓨터공학과",
            "track_override": "자동 분류",
            "gpa": 3.65,
            "toeic": 800,
            "has_cert_or_intern": True,
            "selected_sectors": [],
        }

    with st.sidebar:
        st.header("1. 내 스펙 입력")
        dept_text = st.text_input(
            "학과명 입력",
            value=st.session_state.user_profile["dept_text"],
            placeholder="예: 컴퓨터공학과, 경영학과, 영어영문학과",
        )
        auto_track = map_department_to_track(dept_text)
        track_mode = st.radio(
            "계열 분류 방식",
            options=["자동 분류", "이공계", "상경계", "인문사회", "전공무관"],
            index=0,
            help="학과명을 바탕으로 계열을 자동 분류하거나 직접 선택할 수 있습니다.",
        )
        active_track = auto_track if track_mode == "자동 분류" else track_mode
        st.info(f"적용 계열: **{active_track}** (자동 분류 결과: {auto_track})")

        gpa = st.slider(
            "현재 학점 (4.5 만점 기준)",
            min_value=2.00,
            max_value=4.50,
            value=float(st.session_state.user_profile["gpa"]),
            step=0.05,
        )

        with st.expander("추가 스펙(선택 입력)"):
            toeic = st.slider(
                "토익 환산 점수 (또는 예상 점수)",
                min_value=500,
                max_value=990,
                value=int(st.session_state.user_profile["toeic"]),
                step=10,
            )
            has_cert_or_intern = st.checkbox(
                "인턴/프로젝트/직무 관련 자격증 경험 있음",
                value=bool(st.session_state.user_profile["has_cert_or_intern"]),
            )

        all_sectors = sorted(df["sector"].unique().tolist())
        selected_sectors = st.multiselect(
            "관심 산업 분야 필터 (비우면 전체 표시)",
            options=all_sectors,
            default=st.session_state.user_profile["selected_sectors"],
        )

        st.session_state.user_profile = {
            "dept_text": dept_text,
            "track_override": track_mode,
            "gpa": gpa,
            "toeic": toeic,
            "has_cert_or_intern": has_cert_or_intern,
            "selected_sectors": selected_sectors,
        }

    # 추천 점수 계산
    results = []
    for _, row in df.iterrows():
        score, tier, track_note = calculate_match_score(
            row=row,
            user_gpa=gpa,
            user_track=active_track,
            user_toeic=toeic,
            has_cert_or_intern=has_cert_or_intern,
        )
        results.append({
            "기업명": row["company_name"],
            "산업분야": row["sector"],
            "선호계열": row["preferred_tracks"],
            "매칭점수": score,
            "지원구분": tier,
            "계열판정": track_note,
            "기업평균학점": float(row["avg_gpa"]),
            "학점차이": round(gpa - float(row["avg_gpa"]), 2),
            "기업평균토익": int(row["avg_toeic"]),
            "인턴비율(%)": int(row["intern_ratio"]),
            "핵심특징": row["key_perk"],
            "합격전략팁": row["strategy_tip"],
        })

    scored_df = pd.DataFrame(results).sort_values(by="매칭점수", ascending=False)

    if selected_sectors:
        filtered_df = scored_df[scored_df["산업분야"].isin(selected_sectors)]
    else:
        filtered_df = scored_df

    # 상단 요약 지표
    stable_cnt = int((filtered_df["지원구분"] == "안정 지원").sum())
    target_cnt = int((filtered_df["지원구분"] == "적정·소신 지원").sum())
    avg_sample_gpa = round(float(filtered_df["기업평균학점"].mean()), 2) if not filtered_df.empty else 0.0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("분석 대상 기업 수", f"{len(filtered_df)}개")
    c2.metric("안정 지원(78점↑)", f"{stable_cnt}개")
    c3.metric("적정·소신 지원(60~77점)", f"{target_cnt}개")
    c4.metric("선택 분야 평균 학점", f"{avg_sample_gpa:.2f} / 4.5")

    st.divider()

    # 데이터 기반 인사이트 요약
    st.subheader("💡 스펙 포지션 & 채용 인사이트")
    gpa_gap_all = round(gpa - float(df["avg_gpa"].mean()), 2)
    if gpa_gap_all >= 0.1:
        gpa_msg = (
            f"현재 학점({gpa:.2f})은 전체 샘플 기업 평균({df['avg_gpa'].mean():.2f})보다 **+{gpa_gap_all:.2f}** 높아 "
            "정량 스펙에서 유리한 위치입니다. 이제 직무 맞춤형 프로젝트·인턴 경험으로 차별화하는 전략이 효과적입니다."
        )
    elif gpa_gap_all >= -0.15:
        gpa_msg = (
            f"현재 학점({gpa:.2f})은 전체 샘플 기업 평균({df['avg_gpa'].mean():.2f})과 비슷한 **중상위권 구간**입니다. "
            "학점 0.05를 올리는 것보다 직무 역량(포트폴리오·자격증·어학) 보완이 서류 경쟁력을 높이는 데 더 효율적입니다."
        )
    else:
        gpa_msg = (
            f"현재 학점({gpa:.2f})은 전체 샘플 기업 평균({df['avg_gpa'].mean():.2f})보다 낮지만, "
            "전공 적합도(35점)와 직무 경험·어학(25점) 비중이 합산 60점에 달합니다. "
            "전공무관/역량중심 채용 비율이 높은 분야를 우선 공략하고 직무 성과를 구체화하는 전략이 좋습니다."
        )

    st.markdown(f"- **학점 위치 진단:** {gpa_msg}")
    st.markdown(
        "- **분야별 특징 인사이트:** IT·플랫폼 계열은 평균 학점 기준(3.62~3.70)이 상대적으로 유연한 편이나 실무 포트폴리오 비중이 크고, "
        "반도체·금융·공기업 계열은 평균 학점(3.70~3.85)과 어학·필기/전공 기초 역량의 균형이 중요하게 작용합니다."
    )

    st.divider()

    # 탭으로 분야별 묶음 보기 & 전체 표 보기 제공
    tab1, tab2 = st.tabs(["📌 분야별 추천 기업 카드", "📊 전체 비교 테이블"])

    with tab1:
        if filtered_df.empty:
            st.warning("선택한 조건에 맞는 기업이 없습니다. 필터를 초기화해 보세요.")
        else:
            for sector_name, group in filtered_df.groupby("산업분야", sort=False):
                st.markdown(f"### {sector_name}")
                cols = st.columns(2)
                for idx, (_, item) in enumerate(group.iterrows()):
                    with cols[idx % 2]:
                        with st.container(border=True):
                            st.markdown(
                                f"**{item['기업명']}** — `{item['지원구분']}` (**매칭 {item['매칭점수']}점**)"
                            )
                            st.write(
                                f"- 계열: `{item['선호계열']}` ({item['계열판정']})\n"
                                f"- 기준 스펙: 평균 학점 **{item['기업평균학점']:.2f}** (내 학점 대비 `{item['학점차이']:+.2f}`) "
                                f"| 평균 토익 **{item['기업평균토익']}점**\n"
                                f"- 특징: {item['핵심특징']}"
                            )
                            with st.expander("지원 전략 팁 보기"):
                                st.write(item["합격전략팁"])

    with tab2:
        display_cols = [
            "기업명", "산업분야", "지원구분", "매칭점수",
            "기업평균학점", "학점차이", "기업평균토익", "선호계열"
        ]
        st.dataframe(
            filtered_df[display_cols].reset_index(drop=True),
            use_container_width=True,
            hide_index=True,
        )

    st.caption(
        "※ 안내: 본 앱의 기업 스펙·추천 점수는 공개 채용 통계 및 학습용 시뮬레이션 데이터를 바탕으로 산출된 참고 자료이며, "
        "실제 기업의 채용 요강 및 합격 커트라인과 다를 수 있습니다."
    )


if __name__ == "__main__":
    main()
    
    
    
    
    
    
    
    
    
    
    
    
    
    