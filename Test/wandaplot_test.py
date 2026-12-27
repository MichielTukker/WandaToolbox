from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd
import pytest
import pywanda

from wandatoolbox.wanda_plot import (
    PlotImage,
    PlotObject,
    PlotRoute,
    PlotSyschar,
    PlotTable,
    PlotText,
    PlotTimeseries,
    plot,
    plot_7box,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_IMAGE = REPO_ROOT / "Examples" / "example_data" / "wanda_init.png"


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


def _make_pipe(mocker, name, num_elements, s_values, elevations, series, unit_factor=1.0):
    pipe = mocker.MagicMock()
    pipe.get_complete_name_spec.return_value = name
    pipe.get_num_elements.return_value = num_elements

    profile_table = mocker.MagicMock()
    # get_route_data reads [:3], transposes, then takes columns [2, 1] as (s, elevation)
    profile_table.get_float_data.return_value = [
        [0.0] * len(s_values),
        elevations,
        s_values,
    ]
    profile_prop = mocker.MagicMock()
    profile_prop.get_table.return_value = profile_table

    data_prop = mocker.MagicMock()
    data_prop.get_series_pipe.return_value = series
    data_prop.get_unit_factor.return_value = unit_factor

    def get_property(prop_name):
        if prop_name == "Profile":
            return profile_prop
        return data_prop

    pipe.get_property.side_effect = get_property
    return pipe


def test_wandaplot_text(mocker, tmp_path):
    mocker.patch("pywanda.WandaModel")
    model = pywanda.WandaModel(
        r"Examples\example_data\Sewage_transient.wdi",
        r"c:\Program Files (x86)\Deltares\Wanda 4.6\Bin\\",
    )
    pdf_path = tmp_path / "test_wandaplottext.pdf"
    with PdfPages(pdf_path) as pdf:
        counter = 1
        subplots_table = [PlotText("Testing text")]
        plot(
            model,
            subplots_table,
            "Title",
            "Case title",
            "Case description",
            "11201234",
            "Section name",
            f"Fig A.{counter}",
            company_image=None,
            fontsize=10,
        )
        fig = plt.gcf()
        ax_texts = [t.get_text() for t in fig.axes[0].texts]
        fig_texts = [t.get_text() for t in fig.texts]
        assert "Testing text" in ax_texts
        assert "Fig A.1" in fig_texts
        assert "11201234" in fig_texts
        assert not fig.axes[0].axison
        pdf.savefig(fig)

    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0


def test_wandaplot_image(mocker, tmp_path):
    mocker.patch("pywanda.WandaModel")
    model = pywanda.WandaModel(
        r"Examples\example_data\Sewage_transient.wdi",
        r"c:\Program Files (x86)\Deltares\Wanda 4.6\Bin\\",
    )
    img = plt.imread(EXAMPLE_IMAGE)
    pdf_path = tmp_path / "test_wandaplotimage.pdf"
    with PdfPages(pdf_path) as pdf:
        counter = 1
        subplots_table = [PlotImage(img)]
        plot(
            model,
            subplots_table,
            "Title",
            "Case title",
            "Case description",
            "11201234",
            "Section name",
            f"Fig A.{counter}",
            company_image=None,
            fontsize=10,
        )
        fig = plt.gcf()
        assert len(fig.axes[0].images) == 1
        np.testing.assert_array_equal(fig.axes[0].images[0].get_array(), img)
        assert not fig.axes[0].axison
        pdf.savefig(fig)

    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0


def test_wandaplot_table(mocker, tmp_path):
    mocker.patch("pywanda.WandaModel")
    model = pywanda.WandaModel(
        r"Examples\example_data\Sewage_transient.wdi",
        r"c:\Program Files (x86)\Deltares\Wanda 4.6\Bin\\",
    )
    df = pd.DataFrame(np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9]]), columns=["Aaa", "Bbb", "Ccc"])
    pdf_path = tmp_path / "test_wandaplottable.pdf"
    with PdfPages(pdf_path) as pdf:
        counter = 1
        subplots_table = [PlotTable(df, ["Aaa", "Ccc"])]
        plot(
            model,
            subplots_table,
            "Title",
            "Case title",
            "Case description",
            "11201234",
            "Section name",
            f"Fig A.{counter}",
            company_image=None,
            fontsize=10,
        )
        fig = plt.gcf()
        assert len(fig.axes[0].tables) == 1
        table = fig.axes[0].tables[0]
        assert table[(0, 0)].get_text().get_text() == "Aaa"
        assert table[(0, 1)].get_text().get_text() == "Ccc"
        assert table[(1, 0)].get_text().get_text() == "1"
        assert table[(3, 1)].get_text().get_text() == "9"
        pdf.savefig(fig)

    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0


def test_wandaplot_route(mocker, tmp_path):
    model = mocker.MagicMock()
    model.get_time_steps.return_value = [0.0, 1.0, 2.0]

    pipe1 = _make_pipe(
        mocker,
        "PIPE P1",
        num_elements=2,
        s_values=[0.0, 50.0, 100.0],
        elevations=[10.0, 12.0, 14.0],
        series=[[20.0, 25.0, 22.0], [21.0, 30.0, 19.0], [22.0, 28.0, 18.0]],
        unit_factor=1.0,
    )
    pipe2 = _make_pipe(
        mocker,
        "PIPE P2",
        num_elements=1,
        s_values=[0.0, 50.0],
        elevations=[14.0, 16.0],
        series=[[23.0, 32.0, 20.0], [24.0, 35.0, 17.0]],
        unit_factor=1.0,
    )

    route_plot = PlotRoute(
        pipes=[pipe1, pipe2],
        annotations=[1, 1],
        prop="Pressure",
        times=["max", "min", 0, 2.0],
        title="Route pressure",
        xlabel="Distance (m)",
        ylabel="Pressure (barg)",
        plot_elevation=True,
        plot_text=[[50.0, 20.0, 2.0, 3.0, "High point"]],
    )

    pdf_path = tmp_path / "test_wandaplotroute.pdf"
    with PdfPages(pdf_path) as pdf:
        plot(
            model,
            [route_plot],
            "Title",
            "Case title",
            "Case description",
            "11201234",
            "Section name",
            "Fig A.1",
            company_image=None,
            fontsize=10,
        )
        fig = plt.gcf()
        ax = fig.axes[0]
        lines_by_label = {line.get_label(): line for line in ax.get_lines() if not line.get_label().startswith("_")}
        assert set(lines_by_label.keys()) == {"max", "min", "0 s", "2.0 s", "Elevation"}
        marker_lines = [line for line in ax.get_lines() if line.get_label().startswith("_")]
        assert len(marker_lines) == 1
        np.testing.assert_allclose(marker_lines[0].get_xdata(), [50.0])
        np.testing.assert_allclose(marker_lines[0].get_ydata(), [20.0])
        assert lines_by_label["max"].get_linestyle() == "--"
        assert lines_by_label["max"].get_color() == "r"
        assert lines_by_label["min"].get_linestyle() == "-."
        assert lines_by_label["min"].get_color() == "k"
        assert lines_by_label["0 s"].get_color() == "C0"
        assert lines_by_label["2.0 s"].get_color() == "C1"
        np.testing.assert_allclose(lines_by_label["max"].get_ydata(), [25.0, 30.0, 28.0, 32.0, 35.0])
        np.testing.assert_allclose(lines_by_label["min"].get_ydata(), [20.0, 19.0, 18.0, 20.0, 17.0])
        np.testing.assert_allclose(lines_by_label["Elevation"].get_xdata(), [0.0, 50.0, 100.0, 100.0, 150.0])

        texts = [t.get_text() for t in ax.texts]
        assert "High point" in texts
        assert "PIPE P1" in texts
        assert "PIPE P2" in texts
        assert ax.get_title() == "Route pressure"
        assert ax.get_xlabel() == "Distance (m)"
        assert ax.get_ylabel() == "Pressure (barg)"
        pdf.savefig(fig)

    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0


@pytest.mark.parametrize("prop_name", ["Velocity", "Discharge"])
def test_wandaplot_route_takes_abs_for_flow_properties(mocker, prop_name):
    model = mocker.MagicMock()
    model.get_time_steps.return_value = [0.0, 1.0]
    pipe = _make_pipe(
        mocker,
        "PIPE P1",
        num_elements=1,
        s_values=[0.0, 10.0],
        elevations=[0.0, 0.0],
        series=[[-2.5, 3.0], [-4.0, -1.0]],
        unit_factor=1.0,
    )
    route_plot = PlotRoute(
        pipes=[pipe],
        annotations=[1],
        prop=prop_name,
        times=[0],
        title=prop_name,
        xlabel="s",
        ylabel=prop_name,
        plot_elevation=False,
    )
    _, ax = plt.subplots()
    route_plot.plot(model, ax)
    lines_by_label = {line.get_label(): line for line in ax.get_lines()}
    assert "Elevation" not in lines_by_label
    np.testing.assert_allclose(lines_by_label["0 s"].get_ydata(), [2.5, 4.0])


def test_plot_route_mismatched_lengths_raises():
    with pytest.raises(ValueError, match="same length"):
        PlotRoute(pipes=["P1", "P2"], annotations=[1], prop="Head", times=[0])


def test_wandaplot_time(mocker, tmp_path):
    model = mocker.MagicMock()
    model.get_time_steps.return_value = [0.0, 1.0, 2.0, 3.0]

    comp_prop = mocker.MagicMock()
    comp_prop.get_unit_factor.return_value = 1e-5
    comp_prop.get_series.return_value = [1e5, 2e5, 1.5e5, 3e5]
    comp = mocker.MagicMock()
    comp.get_property.return_value = comp_prop

    node_prop = mocker.MagicMock()
    node_prop.get_unit_factor.return_value = 1.0
    node_prop.get_series.return_value = [10.0, 12.0, 11.0, 13.0]
    node = mocker.MagicMock()
    node.get_property.return_value = node_prop

    def get_component(name):
        if name == "PIPE P1":
            return comp
        raise ValueError(f"Unknown component {name}")

    model.get_component.side_effect = get_component
    model.get_node.return_value = node

    ts_plot = PlotTimeseries(
        collection=[
            ("PIPE P1", "Pressure", "Pipe P1 pressure"),
            ("NODE N1", "Head", "Node N1 head"),
        ],
        title="Transient response",
        xlabel="Time (s)",
        ylabel="Value",
    )

    pdf_path = tmp_path / "test_wandaplottime.pdf"
    with PdfPages(pdf_path) as pdf:
        plot(
            model,
            [ts_plot],
            "Title",
            "Case title",
            "Case description",
            "11201234",
            "Section name",
            "Fig A.2",
            company_image=None,
            fontsize=10,
        )
        fig = plt.gcf()
        ax = fig.axes[0]
        lines_by_label = {line.get_label(): line for line in ax.get_lines()}
        assert set(lines_by_label.keys()) == {"Pipe P1 pressure", "Node N1 head"}
        np.testing.assert_allclose(lines_by_label["Pipe P1 pressure"].get_xdata(), [0.0, 1.0, 2.0, 3.0])
        np.testing.assert_allclose(lines_by_label["Pipe P1 pressure"].get_ydata(), [1.0, 2.0, 1.5, 3.0])
        np.testing.assert_allclose(lines_by_label["Node N1 head"].get_ydata(), [10.0, 12.0, 11.0, 13.0])
        model.get_node.assert_called_once_with("NODE N1")
        assert ax.get_title() == "Transient response"
        pdf.savefig(fig)

    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0


def test_wandaplot_syschar(mocker, tmp_path):
    model = mocker.MagicMock()
    df = pd.DataFrame({"name": ["S1"], "Min": [0.1], "Max": [0.2]})

    mock_get_syschar = mocker.patch(
        "wandatoolbox.wanda_plot.get_syschar",
        side_effect=[
            ([0.0, 0.01, 0.02], [10.0, 15.0, 22.0]),
            ([0.0, 0.01, 0.02], [12.0, 18.0, 26.0]),
        ],
    )

    syschar_plot = PlotSyschar(
        component_name="BOUNDQ S2",
        max_flowrate=0.02,
        description="Supplier 2",
        discharge_dataframe=df,
        supplier_column="name",
        scenario_names=["Min", "Max"],
        number_of_points=3,
        title="System characteristic",
        xlabel="Discharge (m3/day)",
        ylabel="Head (m)",
    )

    pdf_path = tmp_path / "test_wandaplotsyschar.pdf"
    with PdfPages(pdf_path) as pdf:
        plot(
            model,
            [syschar_plot],
            "Title",
            "Case title",
            "Case description",
            "11201234",
            "Section name",
            "Fig A.3",
            company_image=None,
            fontsize=10,
        )
        fig = plt.gcf()
        ax = fig.axes[0]
        assert mock_get_syschar.call_count == 2
        assert mock_get_syschar.call_args_list[0].args == (model, df, "BOUNDQ S2", 0.02, "Min", 3)
        assert mock_get_syschar.call_args_list[1].args == (model, df, "BOUNDQ S2", 0.02, "Max", 3)

        lines_by_label = {line.get_label(): line for line in ax.get_lines()}
        assert set(lines_by_label.keys()) == {"Min", "Max"}
        expected_q = np.array([0.0, 0.01, 0.02]) * 3600 * 24
        np.testing.assert_allclose(lines_by_label["Min"].get_xdata(), expected_q)
        np.testing.assert_allclose(lines_by_label["Min"].get_ydata(), [10.0, 15.0, 22.0])
        np.testing.assert_allclose(lines_by_label["Max"].get_ydata(), [12.0, 18.0, 26.0])
        assert lines_by_label["Min"].get_marker() == "o"
        assert lines_by_label["Min"].get_linestyle() == "--"
        assert lines_by_label["Min"].get_color() == "C0"
        assert lines_by_label["Max"].get_color() == "C1"
        pdf.savefig(fig)

    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0


def test_plot_object_base_and_plot_finish_scaling_and_limits():
    base = PlotObject(title="Base", xlabel="X", ylabel="Y", xscale=2.0, yscale=10.0)
    with pytest.raises(NotImplementedError):
        base.plot(None, None)

    _, ax = plt.subplots()
    (line,) = ax.plot([0.0, 4.0], [1.0, 2.0], label="sig")
    base._plot_finish(ax)
    # y scaled to [0.1, 0.2] -> (ymax - ymin) < 1 and ymax < 1 -> ymax bumped to 100
    np.testing.assert_allclose(line.get_xdata(), [0.0, 2.0])
    np.testing.assert_allclose(line.get_ydata(), [0.1, 0.2])
    assert ax.get_xlim() == pytest.approx((0.0, 2.0))
    assert ax.get_ylim()[1] == pytest.approx(100.0)
    assert ax.get_legend() is not None

    explicit = PlotObject(xmin=1.0, xmax=5.0, ymin=-2.0, ymax=8.0)
    _, ax2 = plt.subplots()
    ax2.plot([0.0, 10.0], [0.0, 10.0], label="exp")
    explicit._plot_finish(ax2)
    assert ax2.get_xlim() == pytest.approx((1.0, 5.0))
    assert ax2.get_ylim() == pytest.approx((-2.0, 8.0))


def test_plot_multiple_subplots_and_plot_7box_options():
    custom_img = np.ones((4, 4, 3), dtype=float)
    custom_date = date(2025, 3, 14)

    fig = plt.figure(figsize=(8.27, 11.69))
    plot_7box(
        fig,
        "Main Title",
        "Case A",
        "Desc",
        "987654",
        "Sec 1",
        "Fig 1",
        company_name="Acme",
        software_version="Wanda 4.8",
        company_image=custom_img,
        date=custom_date,
        fontsize=9,
    )
    texts = [t.get_text() for t in fig.texts]
    assert "Main Title\nCase A\nDesc" in texts
    assert "Sec 1" in texts
    assert "987654" in texts
    assert "Acme" in texts
    assert "14-03-2025" in texts
    assert "Fig 1" in texts
    assert "Wanda 4.8" in texts
    assert any(isinstance(p, Rectangle) for p in fig.axes[0].patches)
    np.testing.assert_array_equal(fig.axes[1].images[0].get_array(), custom_img)

    # NaN date falls back to today's date
    fig_nan = plt.figure()
    plot_7box(fig_nan, "T", "C", "D", 123, "S", "F", date=float("nan"))
    nan_texts = [t.get_text() for t in fig_nan.texts]
    assert date.today().strftime("%d-%m-%Y") in nan_texts

    # Multiple subplots on one page
    plot(
        None,
        [PlotText("Top"), PlotText("Bottom")],
        "T",
        "C",
        "D",
        "12345",
        "S",
        "Fig M.1",
        company_image=custom_img,
        date=custom_date,
    )
    multi_fig = plt.gcf()
    assert multi_fig.axes[0].texts[0].get_text() == "Top"
    assert multi_fig.axes[1].texts[0].get_text() == "Bottom"
