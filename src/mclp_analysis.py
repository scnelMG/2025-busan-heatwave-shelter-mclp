from __future__ import annotations

import argparse
from math import atan2, cos, radians, sin, sqrt
from pathlib import Path

import numpy as np
import pandas as pd
import pulp
from sklearn.preprocessing import MinMaxScaler

DEMAND_COLUMNS = [
    "격자_총노인수", "격자_독거노인수", "인구수(격자)", "노년부양비", "노령화지수",
    "인근_지하철역_거리", "인근_버스정류장_거리", "평균기온(6~9월)",
    "최고기온(6~9월)", "폭염일수", "열대야일수",
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_km = 6371.0
    delta_lat = radians(lat2 - lat1)
    delta_lon = radians(lon2 - lon1)
    a = sin(delta_lat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(delta_lon / 2) ** 2
    return earth_radius_km * 2 * atan2(sqrt(a), sqrt(1 - a))


def calculate_demand(grid: pd.DataFrame) -> pd.DataFrame:
    missing = set(DEMAND_COLUMNS).difference(grid.columns)
    if missing:
        raise ValueError(f"수요 계산에 필요한 열이 없습니다: {sorted(missing)}")
    result = grid.copy()
    values = result[DEMAND_COLUMNS].apply(pd.to_numeric, errors="coerce").fillna(0)
    normalized = pd.DataFrame(
        MinMaxScaler().fit_transform(values), columns=DEMAND_COLUMNS, index=result.index
    )
    for column in ("인근_지하철역_거리", "인근_버스정류장_거리"):
        normalized[column] = 1 - normalized[column]
    probabilities = normalized.div(normalized.sum(axis=0).replace(0, 1), axis=1).clip(lower=1e-12)
    entropy = -(probabilities * np.log(probabilities)).sum(axis=0) / np.log(len(normalized))
    information = 1 - entropy
    result["demand"] = normalized.mul(information / information.sum(), axis=1).sum(axis=1)
    return result


def existing_coverage(demand_points: pd.DataFrame, shelters: pd.DataFrame, radius_km: float) -> np.ndarray:
    covered = np.zeros(len(demand_points), dtype=bool)
    shelter_coordinates = shelters[["위도", "경도"]].dropna().to_numpy()
    for demand_index, point in enumerate(demand_points[["격자_위도", "격자_경도"]].to_numpy()):
        covered[demand_index] = any(
            haversine_km(point[0], point[1], shelter[0], shelter[1]) <= radius_km
            for shelter in shelter_coordinates
        )
    return covered


def solve_mclp(
    demand_points: pd.DataFrame, existing_is_covered: np.ndarray, facilities_to_add: int, radius_km: float
) -> pd.DataFrame:
    if facilities_to_add < 1:
        raise ValueError("추가 시설 수는 1 이상이어야 합니다.")
    uncovered = demand_points.loc[~existing_is_covered].copy()
    if facilities_to_add > len(uncovered):
        raise ValueError("추가 시설 수가 후보지 수보다 많습니다.")
    point_coordinates = demand_points[["격자_위도", "격자_경도"]].to_numpy()
    candidate_coordinates = uncovered[["격자_위도", "격자_경도"]].to_numpy()
    adjacent_candidates = [
        [
            candidate_index
            for candidate_index, candidate in enumerate(candidate_coordinates)
            if haversine_km(point[0], point[1], candidate[0], candidate[1]) <= radius_km
        ]
        for point in point_coordinates
    ]
    model = pulp.LpProblem("maximum_covering_location", pulp.LpMaximize)
    choose = pulp.LpVariable.dicts("choose", range(len(uncovered)), cat=pulp.LpBinary)
    covered = pulp.LpVariable.dicts("covered", range(len(demand_points)), cat=pulp.LpBinary)
    model += pulp.lpSum(float(demand_points.iloc[i]["demand"]) * covered[i] for i in range(len(demand_points)))
    for index, candidates in enumerate(adjacent_candidates):
        if existing_is_covered[index]:
            model += covered[index] == 1
        elif candidates:
            model += covered[index] <= pulp.lpSum(choose[candidate] for candidate in candidates)
        else:
            model += covered[index] == 0
    model += pulp.lpSum(choose.values()) == facilities_to_add
    status = model.solve(pulp.PULP_CBC_CMD(msg=False))
    if pulp.LpStatus[status] != "Optimal":
        raise RuntimeError(f"MCLP 풀이에 실패했습니다: {pulp.LpStatus[status]}")
    selected = [index for index in range(len(uncovered)) if pulp.value(choose[index]) > 0.5]
    return uncovered.iloc[selected].copy()


def main() -> None:
    parser = argparse.ArgumentParser(description="MCLP 기반 무더위쉼터 추가 입지 분석")
    parser.add_argument("--district", required=True, help="분석할 시군구명")
    parser.add_argument("--facilities", type=int, required=True, help="추가 시설 수")
    parser.add_argument("--radius-km", type=float, default=0.28, help="접근 반경(km), 기본값 0.28")
    parser.add_argument("--grid-data", type=Path, default=Path("data/격자별_데이터_통합.csv"))
    parser.add_argument("--shelter-data", type=Path, default=Path("data/무더위쉼터_후보라벨링_열정리_최종.csv"))
    parser.add_argument("--output", type=Path, required=True, help="선정 결과 CSV 경로")
    args = parser.parse_args()
    grids = pd.read_csv(args.grid_data)
    shelters = pd.read_csv(args.shelter_data)
    district_rows = grids.loc[grids["시군구명"] == args.district]
    if district_rows.empty:
        raise ValueError(f"격자 데이터에 '{args.district}'가 없습니다.")
    district_grids = calculate_demand(district_rows)
    district_shelters = shelters.loc[shelters["구"] == args.district]
    covered = existing_coverage(district_grids, district_shelters, args.radius_km)
    selected = solve_mclp(district_grids, covered, args.facilities, args.radius_km)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    selected.to_csv(args.output, index=False, encoding="utf-8-sig")
    print(f"{len(selected)}개 후보지를 {args.output}에 저장했습니다.")


if __name__ == "__main__":
    main()
