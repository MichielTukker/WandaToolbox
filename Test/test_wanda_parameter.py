import queue
from datetime import date

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
import pandas as pd
from pypdf import PdfReader
import pytest

from wandatoolbox.wanda_parameter import (
    FigureDate,
    WandaParameter,
    WandaParameterScript,
    WandaScenario,
    do_work,
    main,
    merge_pdf,
    parse_figures,
    parse_text_data,
)


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


def _write_single_page_pdf(path, text):
    with PdfPages(path) as pdf:
        fig, ax = plt.subplots()
        ax.text(0.5, 0.5, text)
        pdf.savefig(fig)
        plt.close(fig)


class _FakeWandaProperty:
    def __init__(self, unit_factor=1.0, extr_min=0.0, extr_max=10.0, disused=False, series=None):
        self._unit_factor = unit_factor
        self._extr_min = extr_min
        self._extr_max = extr_max
        self._disused = disused
        self._series = series if series is not None else [1.0, 2.0]
        self.scalar_values = []

    def get_unit_factor(self):
        return self._unit_factor

    def set_scalar(self, value):
        self.scalar_values.append(value)

    def get_extr_min(self):
        return self._extr_min

    def get_extr_max(self):
        return self._extr_max

    def is_disused(self):
        return self._disused

    def get_series(self):
        return self._series


def test_merge_pdf(tmp_path):
    pdf1 = tmp_path / "p1.pdf"
    pdf2 = tmp_path / "p2.pdf"
    merged = tmp_path / "merged.pdf"
    _write_single_page_pdf(pdf1, "Page 1")
    _write_single_page_pdf(pdf2, "Page 2")

    merge_pdf([str(pdf1), str(pdf2)], str(merged))

    reader = PdfReader(str(merged))
    assert len(reader.pages) == 2


def test_parse_figures_timeseries_and_routes():
    ts_df = pd.DataFrame(
        {
            "fig": ["A", "A", "A", "B"],
            "plot": [1, 1, 2, 1],
            "title": ["T1", "DUP_IGNORED", "T2", "T3"],
            "Xlabel": ["x1", "xdup", "x2", "x3"],
            "Ylabel": ["y1", "ydup", "y2", "y3"],
            "Xmin": [0, 99, 0, 0],
            "Xtick": [1, 99, 2, 5],
            "Xmax": [10, 99, 20, 50],
            "Xscale": [1, 99, 1, 1],
            "Ymin": [0, 99, -5, 0],
            "Ytick": [2, 99, 5, 10],
            "Ymax": [20, 99, 25, 100],
            "Yscale": [1, 99, 1, 1],
        }
    )
    parsed_ts = parse_figures(ts_df)
    assert set(parsed_ts.keys()) == {"A", "B"}
    assert set(parsed_ts["A"].keys()) == {1, 2}
    assert isinstance(parsed_ts["A"][1], FigureDate)
    assert parsed_ts["A"][1].title == "T1"
    assert parsed_ts["A"][1].x_axis == (0, 1, 10, 1)
    assert parsed_ts["A"][1].y_axis == (0, 2, 20, 1)
    assert parsed_ts["A"][1].times == []
    assert parsed_ts["A"][2].title == "T2"

    rt_df = pd.DataFrame(
        {
            "fig": ["R"],
            "plot": [1],
            "title": ["Route"],
            "Xlabel": ["s"],
            "Ylabel": ["H"],
            "Xmin": [0],
            "Xtick": [10],
            "Xmax": [100],
            "Xscale": [1],
            "Ymin": [0],
            "Ytick": [5],
            "Ymax": [50],
            "Yscale": [1],
            "times": ["max"],
            "Unnamed: 14": ["min"],
            "Unnamed: 15": [np.nan],
            "Unnamed: 16": [0],
            "Legend": ["L"],
        }
    )
    parsed_rt = parse_figures(rt_df)
    assert parsed_rt["R"][1].times == ["max", "min", 0]


def test_parse_text_data():
    df = pd.DataFrame(
        {
            "fig": ["A", "A", "A", "B"],
            "plot": [1, 1, 2, 1],
            "x": [1.0, 2.0, 3.0, 4.0],
            "y": [10.0, 20.0, 30.0, 40.0],
            "text": ["p1", "p2", "p3", "p4"],
            "dx": [0.1, 0.2, 0.3, 0.4],
            "dy": [0.5, 0.6, 0.7, 0.8],
        }
    )
    parsed = parse_text_data(df)
    assert parsed == {
        "A": {
            1: [[1.0, 10.0, 0.1, 0.5, "p1"], [2.0, 20.0, 0.2, 0.6, "p2"]],
            2: [[3.0, 30.0, 0.3, 0.7, "p3"]],
        },
        "B": {
            1: [[4.0, 40.0, 0.4, 0.8, "p4"]],
        },
    }
    assert parse_text_data(df.iloc[0:0]) == {}


def test_do_work_drains_queue(mocker):
    mocker.patch("wandatoolbox.wanda_parameter.time.sleep")
    todo = queue.Queue()
    done = queue.Queue()
    todo.put(lambda: "res-1")
    todo.put(lambda: "res-2")

    do_work(todo, done)
    assert todo.empty()
    assert [done.get(), done.get()] == ["res-1", "res-2"]
    assert done.empty()


def test_wanda_parameter_properties_set_and_results(mocker):
    mocker.patch("wandatoolbox.wanda_parameter.pywanda.WandaProperty", _FakeWandaProperty)

    # Strips whitespace and turns NaN legend into None
    p_nan = WandaParameter(" PIPE ", " Pressure ", legend=float("nan"))
    assert p_nan.wanda_component == "PIPE"
    assert p_nan.wanda_property == "Pressure"
    assert p_nan.legend is None

    # GENERAL lookup
    gen_prop = _FakeWandaProperty(unit_factor=2.0, extr_min=3.0, extr_max=9.0, series=[1.0, 3.0])
    model = mocker.MagicMock()
    model.get_property.return_value = gen_prop
    p_gen = WandaParameter("general", "Density", value=10.0, output="Series")
    p_gen.set_parameter(model)
    assert gen_prop.scalar_values == [pytest.approx(5.0)]
    assert p_gen.get_series(model) == [[2.0, 6.0]]

    # None value does not touch model
    p_none = WandaParameter("PIPE", "Head", value=None)
    p_none.set_parameter(model)
    assert p_none.get_result_extreme(model) is None
    assert p_none.get_series(model) == []

    # Keyword component + node + signal line lookups and Disuse callable
    disuse_fn = mocker.MagicMock()
    comp = mocker.MagicMock()
    comp.contains_property.return_value = False
    comp.set_disused = disuse_fn

    node_prop = _FakeWandaProperty(unit_factor=1.0, extr_min=-4.0, extr_max=7.0)
    node = mocker.MagicMock()
    node.contains_property.return_value = True
    node.get_property.return_value = node_prop

    sig_prop = _FakeWandaProperty(unit_factor=1.0, extr_min=-1.0, extr_max=15.0, disused=True)
    sig = mocker.MagicMock()
    sig.contains_property.return_value = True
    sig.get_property.return_value = sig_prop

    model.get_components_with_keyword.return_value = [comp]
    model.component_exists.return_value = False
    model.get_nodes_with_keyword.return_value = []
    model.node_exists.return_value = True
    model.get_node.return_value = node
    model.get_signal_lines_with_keyword.return_value = []
    model.sig_line_exists.return_value = True
    model.get_signal_line.return_value = sig

    p_disuse = WandaParameter("KW", "Disuse", value=True)
    p_disuse.set_parameter(model)
    disuse_fn.assert_called_once_with(True)

    # Min / Max across node and disused signal line (signal line excluded from Max)
    model.get_components_with_keyword.return_value = []
    p_min = WandaParameter("ITEM", "Head", output="Min")
    assert p_min.get_result_extreme(model) == pytest.approx(-4.0)
    p_max = WandaParameter("ITEM", "Head", output="Max")
    assert p_max.get_result_extreme(model) == pytest.approx(7.0)

    # Missing property raises Exception
    model.node_exists.return_value = False
    model.sig_line_exists.return_value = False
    p_missing = WandaParameter("UNKNOWN", "Nope", output="Min")
    with pytest.raises(Exception, match="Nope does not exist for UNKNOWN"):
        p_missing.get_properties(model)


def test_wanda_parameter_exact_component_and_create_graphs(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    prop = _FakeWandaProperty(unit_factor=1.0)
    comp = mocker.MagicMock()
    comp.contains_property.return_value = True
    comp.get_property.return_value = prop

    sig = mocker.MagicMock()
    sig.contains_property.return_value = True
    sig.get_property.return_value = prop

    model = mocker.MagicMock()
    model.get_components_with_keyword.return_value = []
    model.component_exists.return_value = True
    model.get_component.return_value = comp
    model.get_nodes_with_keyword.return_value = [
        mocker.MagicMock(contains_property=lambda _: True, get_property=lambda _: prop)
    ]
    model.get_signal_lines_with_keyword.return_value = [sig]

    param = WandaParameter("TARGET", "Head")
    assert len(param.get_properties(model)) == 3

    mock_plot = mocker.patch("wandatoolbox.wanda_parameter.plot", side_effect=lambda *args, **kwargs: plt.figure())
    param.create_graphs(model)
    assert (tmp_path / "Document.pdf").exists()
    mock_plot.assert_called_once()


def test_wanda_scenario_run_results_and_graphs(mocker, tmp_path):
    base_model = tmp_path / "base.wdi"
    base_model.write_text("base", encoding="utf-8")

    figure_data = {
        "A": {
            1: FigureDate("TS Title", "Time", "P", (0, 1, 10, 1), (0, 1, 10, 1), []),
            2: FigureDate("Route Title", "s", "H", (0, 10, 100, 1), (0, 10, 50, 1), ["max", "min"]),
        }
    }
    plot_data = {
        "Description": "Desc",
        "Project number": "11201234",
        "Case description": "Case 1",
        "Extra description": "Extra",
        "Appendix": "AppA",
        "Chapter": 3,
        "Case number": 7,
        "Date": date(2025, 1, 2),
    }
    text_data = {"A": {2: [[10.0, 20.0, 1.0, 2.0, "Note"]]}}

    scenario = WandaScenario(str(base_model), r"C:\bin", "scen1", figure_data, plot_data, text_data, only_figure=False)
    assert (tmp_path / "base_scen1.wdi").read_text(encoding="utf-8") == "base"
    assert (tmp_path / "figures").is_dir()

    scenario.add_parameter("GENERAL", "Density", 1000.0)
    scenario.add_output("GENERAL", "Density", "Max")
    scenario.add_output("PIPE P1", "Pressure", "Series", fig_number="A", plot_number=1, legend="P1")
    scenario.add_output("ROUTE1", "Head", "Route", fig_number="A", plot_number=2, legend="R1", direction=-1)
    scenario.add_output("IGNORED", "X", "Other")

    p1 = mocker.MagicMock()
    p1.is_pipe.return_value = True
    valve = mocker.MagicMock()
    valve.is_pipe.return_value = False
    p2 = mocker.MagicMock()
    p2.is_pipe.return_value = True

    model = mocker.MagicMock()
    model.get_route.return_value = ([p1, valve, p2], [-1, -1, 1])

    mocker.patch("wandatoolbox.wanda_parameter.pywanda.WandaModel", return_value=model)
    mocker.patch.object(WandaParameter, "set_parameter")
    mocker.patch.object(WandaParameter, "get_result_extreme", side_effect=[42.0, None, None])
    mocker.patch.object(WandaParameter, "get_series", return_value=[])
    mock_plot = mocker.patch("wandatoolbox.wanda_parameter.plot", side_effect=lambda *args, **kwargs: plt.figure())

    result = scenario.run_scenario()
    assert result == ["scen1", 42.0]
    model.save_model_input.assert_called_once()
    model.run_steady.assert_called_once()
    model.run_unsteady.assert_called_once()
    model.close.assert_called_once()

    assert (tmp_path / "figures" / "AppA_007.pdf").exists()
    mock_plot.assert_called_once()
    plot_objects = mock_plot.call_args.args[1]
    assert len(plot_objects) == 2
    route_obj = plot_objects[1]
    # sum(directions)=-1 flips once, direction=-1 flips back to original order, valve filtered out
    assert route_obj.pipes == [p1, p2]
    assert route_obj.annotations == [-1, 1]
    assert route_obj.plot_elevation is True
    assert route_obj.plot_text == [[10.0, 20.0, 1.0, 2.0, "Note"]]

    # only_figures=True skips copying and simulation, calls reload_output
    scenario_only = WandaScenario(str(base_model), r"C:\bin", "scen2", figure_data, plot_data, {}, only_figure=True)
    assert not (tmp_path / "base_scen2.wdi").exists()
    model2 = mocker.MagicMock()
    mocker.patch("wandatoolbox.wanda_parameter.pywanda.WandaModel", return_value=model2)
    mocker.patch.object(scenario_only, "get_results", return_value=["scen2"])
    mocker.patch.object(scenario_only, "create_graphs")
    assert scenario_only.run_scenario() == ["scen2"]
    model2.reload_output.assert_called_once()
    model2.run_steady.assert_not_called()
    model2.close.assert_called_once()


def _write_test_workbook(path, include_direction=True, empty_route_points=False):
    cases_rows = [
        ["Include", "Number", "Description", "Extra", "Appendix", "Chapter", "Date", "Name", "GENERAL"],
        [11201234, np.nan, "Proj desc", np.nan, np.nan, np.nan, np.nan, np.nan, "Density"],
        [0, 1, "Skipped include", "e", "AppA", 1, date(2025, 1, 1), "skip_inc", 999.0],
        [1, np.nan, "Skipped nan", "e", "AppA", 1, date(2025, 1, 1), "skip_nan", 998.0],
        [1, 1, "Case A", "ea", "AppA", 1, date(2025, 1, 1), "case_a", 1000.0],
        [1, 2, "Case B", "eb", "AppA", 2, date(2025, 1, 2), "case_b", 1025.0],
    ]
    output_df = pd.DataFrame([["PIPE P1", "Pressure", "Max"]], columns=["name", "property", "value"])
    tplots_df = pd.DataFrame(
        [
            {
                "name": "PIPE P1",
                "property": "Pressure",
                "fig": "F1",
                "plot": 1,
                "Legend": "P1",
                "title": "TS",
                "Xlabel": "t",
                "Ylabel": "p",
                "Xmin": 0,
                "Xtick": 1,
                "Xmax": 10,
                "Xscale": 1,
                "Ymin": 0,
                "Ytick": 1,
                "Ymax": 10,
                "Yscale": 1,
            }
        ]
    )
    rplots_row = {
        "name": "ROUTE1",
        "property": "Head",
        "fig": "F2",
        "plot": 1,
        "Legend": "R1",
        "title": "RT",
        "Xlabel": "s",
        "Ylabel": "H",
        "Xmin": 0,
        "Xtick": 10,
        "Xmax": 100,
        "Xscale": 1,
        "Ymin": 0,
        "Ytick": 5,
        "Ymax": 50,
        "Yscale": 1,
        "times": "max",
        "Unnamed: 17": "min",
        "End": "",
    }
    if include_direction:
        rplots_row["Direction"] = -1
    rplots_df = pd.DataFrame([rplots_row])
    if empty_route_points:
        route_points_df = pd.DataFrame(columns=["fig", "plot", "x", "y", "text", "dx", "dy"])
    else:
        route_points_df = pd.DataFrame([{"fig": "F2", "plot": 1, "x": 10, "y": 20, "text": "Valve", "dx": 1, "dy": 2}])

    with pd.ExcelWriter(path) as writer:
        pd.DataFrame(cases_rows).to_excel(writer, sheet_name="Cases", index=False, header=False)
        output_df.to_excel(writer, sheet_name="Output", index=False)
        tplots_df.to_excel(writer, sheet_name="Tplots", index=False)
        rplots_df.to_excel(writer, sheet_name="Rplots", index=False)
        route_points_df.to_excel(writer, sheet_name="route_points", index=False)


def test_wanda_parameter_script_parse_and_run(mocker, tmp_path):
    base_model = tmp_path / "model.wdi"
    base_model.write_text("model", encoding="utf-8")
    xlsx_path = tmp_path / "cases.xlsx"
    _write_test_workbook(xlsx_path, include_direction=True, empty_route_points=False)

    script = WandaParameterScript(str(base_model), r"C:\bin", str(xlsx_path), only_figures=True)
    script.parse_excel_file()

    assert len(script.scenarios) == 2
    assert [s.name for s in script.scenarios] == ["case_a", "case_b"]
    assert script.output_component == ["PIPE P1"]
    assert script.output_properties == ["Pressure"]
    assert script.output_value == ["Max"]
    assert script.scenarios[0].parameters[0].value == pytest.approx(1000.0)
    assert script.scenarios[1].parameters[0].value == pytest.approx(1025.0)
    assert script.scenarios[0].output[2].direction == -1
    assert script.scenarios[0].text_data == {"F2": {1: [[10, 20, 1, 2, "Valve"]]}}
    assert len(script.appendix["AppA"]) == 2

    # Run scenarios using in-process fake Queue/Process
    mocker.patch("wandatoolbox.wanda_parameter.time.sleep")
    mocker.patch("wandatoolbox.wanda_parameter.mp.Queue", side_effect=lambda: queue.Queue())

    class _FakeProcess:
        def __init__(self, target, args):
            self._target = target
            self._args = args

        def start(self):
            self._target(*self._args)

        def join(self):
            return None

    mocker.patch("wandatoolbox.wanda_parameter.mp.Process", _FakeProcess)

    fig_dir = tmp_path / "figures"
    for idx, res in enumerate(([script.scenarios[0].name, 12.5], [script.scenarios[1].name, 15.0]), start=1):
        _write_single_page_pdf(fig_dir / f"AppA_{idx:03}.pdf", f"Page {idx}")
        mocker.patch.object(script.scenarios[idx - 1], "run_scenario", return_value=res)

    script.run_scenarios(n_workers=1)

    out_xlsx = tmp_path / "model.xlsx"
    assert out_xlsx.exists()
    out_df = pd.read_excel(out_xlsx, header=[0, 1, 2], index_col=0)
    assert len(out_df) == 2
    assert list(out_df.iloc[:, 0]) == ["case_a", "case_b"]
    assert list(out_df.iloc[:, 1]) == [12.5, 15.0]

    merged_pdf = fig_dir / "AppA.pdf"
    assert merged_pdf.exists()
    assert len(PdfReader(str(merged_pdf)).pages) == 2


def test_wanda_parameter_script_empty_route_points_and_default_direction(tmp_path):
    base_model = tmp_path / "model2.wdi"
    base_model.write_text("model", encoding="utf-8")
    xlsx_path = tmp_path / "cases_empty.xlsx"
    _write_test_workbook(xlsx_path, include_direction=False, empty_route_points=True)

    script = WandaParameterScript(str(base_model), r"C:\bin", str(xlsx_path), only_figures=True)
    script.parse_excel_file()

    assert len(script.scenarios) == 2
    assert script.scenarios[0].text_data == []
    assert script.scenarios[0].output[2].direction == pytest.approx(1.0)


def test_main_loads_config_and_runs_first_scenario(mocker):
    cfg = {
        "General": {"Wanda-bin-directory": r"C:\wanda\bin"},
        "parameterscript": {
            "wanda-model": r"C:\model\test.wdi",
            "excel_sheet": r"C:\model\cases.xlsx",
        },
    }
    mocker.patch("builtins.open", mocker.mock_open(read_data="ignored"))
    mocker.patch("wandatoolbox.wanda_parameter.yaml.load", return_value=cfg)

    fake_scenario = mocker.MagicMock()
    fake_script = mocker.MagicMock()
    fake_script.scenarios = [fake_scenario]
    mock_cls = mocker.patch("wandatoolbox.wanda_parameter.WandaParameterScript", return_value=fake_script)

    main("Steady", False)

    mock_cls.assert_called_once_with(r"C:\model\test.wdi", r"C:\wanda\bin", r"C:\model\cases.xlsx", False)
    fake_script.parse_excel_file.assert_called_once()
    fake_scenario.run_scenario.assert_called_once()
