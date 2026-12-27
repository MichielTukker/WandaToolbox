import numpy as np
import pandas as pd
import pytest

from wandatoolbox.util import (
    get_min_max_pipe,
    get_min_max_pipe_relative,
    get_route_data,
    get_syschar,
)


def _make_pipe(mocker, name, extr_min, extr_max, series, num_elements=1, s_values=None, elevations=None, unit_factor=1.0):
    pipe = mocker.MagicMock()
    pipe.get_complete_name_spec.return_value = name
    pipe.get_num_elements.return_value = num_elements

    data_prop = mocker.MagicMock()
    data_prop.get_extr_min_pipe.return_value = extr_min
    data_prop.get_extr_max_pipe.return_value = extr_max
    data_prop.get_series_pipe.return_value = series
    data_prop.get_unit_factor.return_value = unit_factor

    profile_table = mocker.MagicMock()
    if s_values is not None and elevations is not None:
        profile_table.get_float_data.return_value = [
            [0.0] * len(s_values),
            elevations,
            s_values,
        ]
    profile_prop = mocker.MagicMock()
    profile_prop.get_table.return_value = profile_table

    def get_property(prop_name):
        if prop_name == "Profile":
            return profile_prop
        return data_prop

    pipe.get_property.side_effect = get_property
    return pipe


def test_get_min_max_pipe_scaling_and_clamping(mocker):
    p1 = _make_pipe(mocker, "P1", [-5e4, 1e5], [3e5, 4e5], [])
    p2 = _make_pipe(mocker, "P2", [-2e5, 0.0], [6e5, 2e5], [])

    # -2e5 / 1e5 = -2.0 -> clamped to -0.99
    ret_max, ret_min = get_min_max_pipe([p1, p2], "Pressure", scale_fac=1e5)
    assert ret_max == pytest.approx(6.0)
    assert ret_min == pytest.approx(-0.99)

    # Without clamp when above -0.99
    p3 = _make_pipe(mocker, "P3", [-5e4, 2e4], [2.5e5], [])
    ret_max2, ret_min2 = get_min_max_pipe([p3], "Pressure", scale_fac=1e5)
    assert ret_max2 == pytest.approx(2.5)
    assert ret_min2 == pytest.approx(-0.5)


def test_get_min_max_pipe_empty_raises():
    with pytest.raises(ValueError):
        get_min_max_pipe([], "Pressure")


def test_get_min_max_pipe_relative(mocker):
    p1 = _make_pipe(mocker, "P1", [1.0, 2.0], [4.0, 5.0], [[2.0, 3.0], [4.0, 5.0]])
    p2 = _make_pipe(mocker, "P2", [0.5, 1.5], [3.0, 7.0], [[1.0, 2.0], [2.0, 4.0]])

    # tr_max=7.0, tr_min=0.5, ss_max=4.0, ss_min=1.0
    rel_max, rel_min = get_min_max_pipe_relative([p1, p2], "Pressure")
    assert rel_max == pytest.approx((7.0 + 1.0) / 4.0)
    assert rel_min == pytest.approx((0.5 + 1.0) / (1.0 + 1.0))

    # ss_min clamped to -0.99 when steady-state values fall below -0.99
    p_low = _make_pipe(mocker, "P_low", [-2.0], [5.0], [[-3.0], [2.0]])
    rel_max_low, rel_min_low = get_min_max_pipe_relative([p_low], "Pressure")
    assert rel_max_low == pytest.approx((5.0 + 1.0) / 2.0)
    assert rel_min_low == pytest.approx((-2.0 + 1.0) / (-0.99 + 1.0))


def test_get_route_data_strings_directions_and_times(mocker):
    pipe1 = _make_pipe(
        mocker,
        "P1",
        extr_min=[],
        extr_max=[],
        series=[[10.0, 20.0, 30.0], [40.0, 50.0, 60.0]],
        num_elements=1,
        s_values=[0.0, 100.0],
        elevations=[1.0, 2.0],
        unit_factor=2.0,
    )
    pipe2 = _make_pipe(
        mocker,
        "P2",
        extr_min=[],
        extr_max=[],
        series=[[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]],
        num_elements=1,
        s_values=[0.0, 50.0],
        elevations=[10.0, 20.0],
        unit_factor=1.0,
    )
    model = mocker.MagicMock()
    model.get_component.return_value = pipe1
    model.get_time_steps.return_value = [0.0, 0.5, 1.0]

    input_pipes = ["P1", pipe2]
    s_loc, elev, series_dict, s_prof = get_route_data(
        model,
        input_pipes,
        annotations=[1, -1],
        prop="Head",
        times=["Max", "min_env", 0, 0.9],
    )

    # Caller's list must not be mutated
    assert input_pipes[0] == "P1"
    model.get_component.assert_called_once_with("P1")

    np.testing.assert_allclose(s_loc, [0.0, 100.0, 100.0, 150.0])
    np.testing.assert_allclose(s_prof, [0.0, 100.0, 100.0, 150.0])
    # pipe2 elevation is flipped because annotation == -1
    np.testing.assert_allclose(elev, [1.0, 2.0, 20.0, 10.0])

    # pipe1 scaled by 2.0; pipe2 flipped vertically
    np.testing.assert_allclose(series_dict["Max"], [60.0, 120.0, 6.0, 3.0])
    np.testing.assert_allclose(series_dict["min_env"], [20.0, 80.0, 4.0, 1.0])
    np.testing.assert_allclose(series_dict[0], [20.0, 80.0, 4.0, 1.0])
    # dt = 0.5, round(0.9 / 0.5) = round(1.8) = 2 -> last column
    np.testing.assert_allclose(series_dict[0.9], [60.0, 120.0, 6.0, 3.0])


def test_get_route_data_single_timestep_fallback(mocker):
    pipe = _make_pipe(
        mocker,
        "P1",
        extr_min=[],
        extr_max=[],
        series=[[5.0], [9.0]],
        num_elements=1,
        s_values=[0.0, 10.0],
        elevations=[0.0, 1.0],
        unit_factor=1.0,
    )
    model = mocker.MagicMock()
    model.get_time_steps.return_value = [0.0]

    _, _, series_dict, _ = get_route_data(model, [pipe], [1], "Pressure", [0.4])
    np.testing.assert_allclose(series_dict[0.4], [5.0, 9.0])


def test_get_syschar_with_other_suppliers(mocker):
    df = pd.DataFrame({"name": ["A", "B"], "scen1": [1.5, 2.5]})

    supplier_props = {}
    for name in ("BOUNDQ A", "BOUNDQ B"):
        prop = mocker.MagicMock()
        supplier_props[name] = prop

    target_discharge = mocker.MagicMock()
    target_head = mocker.MagicMock()
    target_head.get_scalar_float.side_effect = [10.0, 14.0, 19.0]

    def get_component(name):
        comp = mocker.MagicMock()
        if name in supplier_props:
            comp.get_property.return_value = supplier_props[name]
        elif name == "BOUNDQ TARGET":

            def get_prop(prop_name):
                if prop_name == "Q_prop":
                    return target_discharge
                return target_head

            comp.get_property.side_effect = get_prop
        else:
            raise AssertionError(f"Unexpected component: {name}")
        return comp

    model = mocker.MagicMock()
    model.get_component.side_effect = get_component

    inputs, outputs = get_syschar(
        model,
        df,
        "BOUNDQ TARGET",
        max_flowrate=2.0,
        scenario="scen1",
        number_of_points=3,
        discharge_parameter="Q_prop",
        result_parameter="H_prop",
    )

    assert inputs == pytest.approx([0.0, 1.0, 2.0])
    assert outputs == [10.0, 14.0, 19.0]
    supplier_props["BOUNDQ A"].set_scalar.assert_called_once_with(1.5)
    supplier_props["BOUNDQ B"].set_scalar.assert_called_once_with(2.5)
    assert [c.args[0] for c in target_discharge.set_scalar.call_args_list] == pytest.approx([0.0, 1.0, 2.0])
    assert model.save_model_input.call_count == 4
    assert model.run_steady.call_count == 3
    assert model.reload_output.call_count == 3


def test_get_syschar_empty_dataframe(mocker):
    df = pd.DataFrame(columns=["name", "scen1"])
    target_discharge = mocker.MagicMock()
    target_head = mocker.MagicMock()
    target_head.get_scalar_float.side_effect = [5.0, 6.0]

    comp = mocker.MagicMock()
    comp.get_property.side_effect = lambda p: target_discharge if p == "Discharge at t = 0 [s]" else target_head
    model = mocker.MagicMock()
    model.get_component.return_value = comp

    inputs, outputs = get_syschar(model, df, "BOUNDQ X", max_flowrate=1.0, scenario="scen1", number_of_points=2)

    assert inputs == pytest.approx([0.0, 1.0])
    assert outputs == [5.0, 6.0]
    model.get_component.assert_called_once_with("BOUNDQ X")
    assert model.save_model_input.call_count == 3
    assert model.run_steady.call_count == 2
    assert model.reload_output.call_count == 2
