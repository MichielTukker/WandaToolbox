import os
from pathlib import Path

import matplotlib.pyplot as plt
import pytest

from wandatoolbox.analysis.monte_carlo import (
    MonteCarloInputProperty,
    MonteCarloOutputProperty,
    WandaMonteCarlo,
    worker,
)


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


def test_input_property_initialize_general_keyword_and_single(mocker):
    model = mocker.MagicMock()
    gen_prop = mocker.MagicMock()
    model.get_property.return_value = gen_prop

    mc_gen = MonteCarloInputProperty("GENERAL", "Bulk modulus", 1.0, 2.0, "uniform")
    mc_gen.initialize_property(model)
    assert mc_gen.is_initialized is True
    assert mc_gen.wanda_prop == [gen_prop]
    model.get_property.assert_called_once_with("Bulk modulus")

    c1 = mocker.MagicMock()
    c1.contains_property.return_value = True
    p1 = mocker.MagicMock()
    c1.get_property.return_value = p1
    c2 = mocker.MagicMock()
    c2.contains_property.return_value = False
    model.get_components_with_keyword.return_value = [c1, c2]

    mc_kw = MonteCarloInputProperty("PIPES", "Wall roughness", 0.0, 1.0, "normal", keyword=True)
    mc_kw.initialize_property(model)
    assert mc_kw.wanda_prop == [p1]

    single_prop = mocker.MagicMock()
    single_comp = mocker.MagicMock()
    single_comp.get_property.return_value = single_prop
    model.get_component.return_value = single_comp

    mc_single = MonteCarloInputProperty("BOUNDH B1", "Head", 1, 5, "Empty")
    mc_single.initialize_property(model)
    assert mc_single.wanda_prop == [single_prop]


def test_input_property_update_distributions_and_lazy_init_once(mocker):
    prop = mocker.MagicMock()
    comp = mocker.MagicMock()
    comp.get_property.return_value = prop
    model = mocker.MagicMock()
    model.get_component.return_value = comp

    mock_uniform = mocker.patch("wandatoolbox.analysis.monte_carlo.random.uniform", return_value=2.5)
    mock_gauss = mocker.patch("wandatoolbox.analysis.monte_carlo.random.gauss", return_value=0.003)
    mock_randint = mocker.patch("wandatoolbox.analysis.monte_carlo.random.randint", return_value=4)

    mc_u = MonteCarloInputProperty("C1", "P1", 1.0, 5.0, "uniform")
    mc_u.update(model)
    mc_u.update(model)
    mock_uniform.assert_called_with(1.0, 5.0)
    assert prop.set_scalar.call_args_list[0].args == (2.5,)
    assert model.get_component.call_count == 1

    mc_n = MonteCarloInputProperty("C1", "P1", 0.002, 0.0005, "normal")
    mc_n.update(model)
    mock_gauss.assert_called_once_with(0.002, 0.0005)
    assert prop.set_scalar.call_args_list[2].args == (0.003,)

    mc_i = MonteCarloInputProperty("C1", "P1", 1, 10, "Empty")
    mc_i.update(model)
    mock_randint.assert_called_once_with(1, 10)
    assert prop.set_scalar.call_args_list[3].args == (4,)


def test_output_property_initialize_and_extremes(mocker):
    model = mocker.MagicMock()
    gen_prop = mocker.MagicMock()
    gen_prop.get_unit_factor.return_value = 2.0
    gen_prop.get_number_of_elements.return_value = 1
    gen_prop.get_extr_min.return_value = 3.0
    gen_prop.get_extr_max.return_value = 8.0
    model.get_property.return_value = gen_prop

    out_gen = MonteCarloOutputProperty("GENERAL", "Prop", extreme="MIN")
    assert out_gen.get_extreme(model) == pytest.approx(6.0)
    assert out_gen.is_initialized is True

    pipe_prop = mocker.MagicMock()
    pipe_prop.get_unit_factor.return_value = 1e-5
    pipe_prop.get_number_of_elements.return_value = 3
    pipe_prop.get_extr_min_pipe.return_value = [2e5, -1e5, 3e5]
    pipe_prop.get_extr_max_pipe.return_value = [4e5, 9e5, 5e5]

    c1 = mocker.MagicMock()
    c1.contains_property.return_value = True
    c1.get_property.return_value = pipe_prop
    c2 = mocker.MagicMock()
    c2.contains_property.return_value = False
    model.get_components_with_keyword.return_value = [c1, c2]

    out_min = MonteCarloOutputProperty("PIPES", "Pressure", keyword=True, extreme="MIN")
    assert out_min.get_extreme(model) == pytest.approx(-1.0)
    assert len(out_min.wanda_prop) == 1

    out_max = MonteCarloOutputProperty("PIPES", "Pressure", keyword=True, extreme="MAX")
    assert out_max.get_extreme(model) == pytest.approx(9.0)

    single_prop = mocker.MagicMock()
    single_prop.get_unit_factor.return_value = 1.0
    single_prop.get_number_of_elements.return_value = 1
    single_prop.get_extr_max.return_value = 12.5
    single_comp = mocker.MagicMock()
    single_comp.get_property.return_value = single_prop
    model.get_component.return_value = single_comp

    out_single = MonteCarloOutputProperty("NODE1", "Head", keyword=False, extreme="MAX")
    assert out_single.get_extreme(model) == pytest.approx(12.5)

    out_single.results = [1.0, 2.0]
    copied = out_single.get_results()
    copied.append(3.0)
    assert out_single.results == [1.0, 2.0]


def test_worker_success_and_error_breaks(mocker):
    model = mocker.MagicMock()
    mock_wm = mocker.patch("wandatoolbox.analysis.monte_carlo.pw.WandaModel", return_value=model)

    inp = mocker.MagicMock()
    out = mocker.MagicMock()
    out.get_extreme.side_effect = [1.5, 2.5]

    results = worker(2, r"C:\cases\demo.wdi", r"C:\work", [inp], [out], worker_id=1)
    assert results == [[1.5], [2.5]]
    mock_wm.assert_called_once_with(
        os.path.join(r"C:\work", "1", "demo.wdi"),
        os.path.join(r"C:\work", "1", "bin") + "\\",
    )
    assert inp.update.call_count == 2
    assert model.save_model_input.call_count == 2
    assert model.run_steady.call_count == 2
    assert model.run_unsteady.call_count == 2
    assert model.reload_input.call_count == 2
    assert model.reload_output.call_count == 2
    model.close.assert_called_once()

    # Error in run_steady stops loop on second run and returns first result
    model_steady_err = mocker.MagicMock()
    model_steady_err.run_steady.side_effect = [None, RuntimeError("steady fail")]
    mock_wm.return_value = model_steady_err
    out_steady = mocker.MagicMock()
    out_steady.get_extreme.return_value = 3.0
    assert worker(3, "demo.wdi", r"C:\work", [inp], [out_steady], worker_id=0) == [[3.0]]
    model_steady_err.close.assert_called_once()

    # Error in run_unsteady stops loop immediately and closes model
    model_unsteady_err = mocker.MagicMock()
    model_unsteady_err.run_unsteady.side_effect = RuntimeError("unsteady fail")
    mock_wm.return_value = model_unsteady_err
    assert worker(2, "demo.wdi", r"C:\work", [inp], [out_steady], worker_id=0) == []
    model_unsteady_err.close.assert_called_once()


def test_wanda_monte_carlo_init_run_plot_and_cleanup(mocker, tmp_path, monkeypatch):
    missing = tmp_path / "does_not_exist"
    with pytest.raises(NotADirectoryError):
        WandaMonteCarlo(mocker.MagicMock(), [], [], work_directory=str(missing))

    monkeypatch.chdir(tmp_path)
    default_mc = WandaMonteCarlo(mocker.MagicMock(), [], [])
    assert default_mc.n_workers == os.cpu_count()
    assert default_mc.work_directory == str(tmp_path)

    src_case = tmp_path / "case.wdi"
    src_case.write_text("dummy case", encoding="utf-8")
    src_bin = tmp_path / "wanda_bin"
    src_bin.mkdir()
    (src_bin / "tool.txt").write_text("bin", encoding="utf-8")

    # Pre-create worker 0 folder to cover rmtree branch
    stale_dir = tmp_path / "0"
    stale_dir.mkdir()
    (stale_dir / "stale.txt").write_text("old", encoding="utf-8")

    model = mocker.MagicMock()
    model.get_case_path.return_value = str(src_case)
    model.get_wandabin.return_value = str(src_bin)

    out_min = MonteCarloOutputProperty("PIPES", "Pressure", keyword=True, extreme="MIN")
    out_max = MonteCarloOutputProperty("PIPES", "Pressure", keyword=True, extreme="MAX")

    fake_results = [
        mocker.MagicMock(get=mocker.MagicMock(return_value=[[1.0, 10.0], [2.0, 12.0]])),
        mocker.MagicMock(get=mocker.MagicMock(return_value=[[3.0, 14.0], [4.0, 16.0]])),
    ]
    fake_pool = mocker.MagicMock()
    fake_pool.apply_async.side_effect = fake_results
    mock_pool_cls = mocker.patch("wandatoolbox.analysis.monte_carlo.mp.Pool", return_value=fake_pool)

    mc = WandaMonteCarlo(model, [], [out_min, out_max], nruns=2, n_workers=1, work_directory=str(tmp_path))
    mc.run(n_workers=2)

    mock_pool_cls.assert_called_once_with(2)
    assert fake_pool.apply_async.call_count == 2
    fake_pool.close.assert_called_once()
    fake_pool.join.assert_called_once()

    for i in ("0", "1"):
        assert (tmp_path / i / "case.wdi").read_text(encoding="utf-8") == "dummy case"
        assert (tmp_path / i / "bin" / "tool.txt").read_text(encoding="utf-8") == "bin"
    assert not (tmp_path / "0" / "stale.txt").exists()

    df = mc.get_results()
    assert list(df.columns) == ["PIPES Pressure_MIN", "PIPES Pressure_MAX"]
    assert df["PIPES Pressure_MIN"].tolist() == [1.0, 2.0, 3.0, 4.0]
    assert df["PIPES Pressure_MAX"].tolist() == [10.0, 12.0, 14.0, 16.0]

    prefix = str(tmp_path / "mc_plot")
    mc.plot_results(filename_prefix=prefix, width=400, height=400)
    assert Path(f"{prefix}_Pressure_MIN.png").exists()
    assert Path(f"{prefix}_Pressure_MAX.png").exists()
    assert Path(f"{prefix}_Pressure_MIN.png").stat().st_size > 0

    mc.cleanup()
    assert not (tmp_path / "0").exists()
    assert not (tmp_path / "1").exists()
