import streamlit as st
# import streamlit_analytics
from components.component import Component
from stages.stage import Stage
import random, os, sys

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.colors as c
import json, pickle
import numpy as np
from stage_calc import *


import plotly.express as px
import logging
import matplotlib as mpl

# from global_var import cmr_path, path_to_mat_lib
from plotting import *
import thermal_conductivity as tc


def arrow_safe(df):
    """Cast object columns to strings so mixed-type cells (numbers, lists, arrays, None) serialize to Arrow."""
    df = df.copy()
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].apply(
                lambda x: "" if x is None else
                (np.array2string(x, precision=3) if isinstance(x, np.ndarray) else str(x))
            )
    return df

# Define Paths

abspath = os.path.abspath(__file__)
file_path = os.path.dirname(abspath)

mpl.style.use(f"{file_path}{os.sep}static{os.sep}CustomMono.mplstyle")
log_file_path = os.path.join(os.path.dirname(__file__), 'thermal_model.log')
if not os.path.exists(log_file_path):
    with open(log_file_path, 'w') as log_file:
        log_file.write("Thermal Model Log File\n")
        log_file.write("======================\n\n")

def default_page_load():
    st.set_page_config("Interactive Thermal Model GUI", page_icon=":thermometer:", layout="wide")
    HORIZONTAL_RED = f"{file_path}{os.sep}static{os.sep}blast-logo.jpg"
    ICON_RED = f"{file_path}{os.sep}static{os.sep}blast-logo.jpg"
    st.logo(HORIZONTAL_RED, icon_image=ICON_RED)
    
default_page_load()

# if not os.path.exists(cmr_path):
#     log_to_file(f"ERROR : path to cryogenics materials properties repository is not found {cmr_path}")
#     exit()

mat_list = tc.tc_utils.get_materials_list() # [folder for folder in os.listdir(path_to_mat_lib) if os.path.isdir(os.path.join(path_to_mat_lib, folder))]
mat_list.sort()

# # Function to generate a random color
def random_color(value = 200):
    cmap = plt.cm.get_cmap('Blues')  # You can choose any colormap you like
    return c.to_hex(cmap(370/value))

def get_color():
    if st.context.theme.type == "light":
        return "#f7f7ff" #"#fff5f5"
    else:
        return "#271d42" # "#4d3e2b"
def get_dark_color():
    return "#6d6bff" #"#ffa1a1"

# Initialize stages and components
if 'main_stage' not in st.session_state:
    st.session_state.main_stage = [] # Stage("Stage 1", high_temp=270.0, low_temp=60.0, color=get_color())
    # Also reset the log file
    with open(log_file_path, 'w') as log_file:
        log_file.write("Thermal Model Log File\n")
        log_file.write("======================\n\n")

# st.write("Session State:", st.session_state)
# Initialize session state
if 'editing_stage_properties' not in st.session_state:
    st.session_state.editing_stage_properties = {}

if 'optimize_clicked' not in st.session_state:
    st.session_state.optimize_clicked = False

if 'optimized' not in st.session_state:
    st.session_state.optimized = False

if 'fits_to_show' not in st.session_state:
    st.session_state.fits_to_show = []

if st.session_state.main_stage == []:
    st.session_state.stages_exist = False
else:
    st.session_state.stages_exist = True
# Include custom CSS
with open(f"{file_path}{os.sep}static{os.sep}styles.css") as f:
    st.markdown(f'<style>{f.read()}</style>', unsafe_allow_html=True)



# Streamlit app
title_area, logo_area = st.columns(2)
title_area.title("Interactive Thermal Model GUI")
logo_area.image(f"{file_path}{os.sep}static{os.sep}blast-logo.jpg", width=200)  # Display the logo in the main body

tabs = st.tabs(["Component Modeling", "Result Tables", "Allocation", "Plots", "Library", "About", "Logs"])

# Main Page Content
with tabs[0]:
    
    # Sidebar for input fields and buttons
    st.sidebar.header("Add Components and Stages")

    # Select the type of component you want to add    
    def get_material_fit_names(mat_name):
        """Gets the names of fits available for a given material.

        If you are wondering why this is working despite path_to_mat_lib not being defined anywhere in this package, the answer is that 
        path_to_mat_lib is also defined in the thermal-model package, thus all relative paths still work.

        Args:
            mat_name (str): The name of the material.

        Returns:
            list: A list of fit names available for the given material.
        """
        # Load the material class from the material pkl file
        with open(os.path.join(path_to_mat_lib, mat_name, f"material.pkl"), 'rb') as f:
            material_obj = pickle.load(f)
        fits_list = [fit.name for fit in material_obj.fits]
        all_fits_file = os.path.join(path_to_mat_lib, mat_name, f"{mat_name}_fits.csv")
        
        return fits_list
        
              
    def sidebar_inputs():
        if st.session_state.main_stage == []:
            st.sidebar.warning("Please add a stage to begin")
            selected_comp_type = "Stage"
                    # Input field for naming the component or stage
            name = st.sidebar.text_input("Name")

            ############################################################
            ############################################################

            # If adding a stage, add T2 temperature
            if selected_comp_type == "Stage":
                low_temp = st.sidebar.number_input("Low Temperature (°K)", key="LowTemp", value=25.0, format="%.1f")
                high_temp = st.sidebar.number_input("High Temperature (°K)", key="HighTemp", value=270.0, format="%.1f")

        else:
            # Select a stage to add the component to
            selected_stage_name = st.sidebar.selectbox("Select Stage to Add Component",
                                                    [st.session_state.main_stage.name] + [stage.name for stage in st.session_state.main_stage.stages])
            component_type_list = ["Stage", "Standard", "A/L", "Coax", "Power per Part"]
            selected_comp_type = st.sidebar.selectbox("Select Component Type", component_type_list)
        
            # Input field for naming the component or stage
            name = st.sidebar.text_input("Name")

            ############################################################
            ############################################################

            # If adding a stage, add T2 temperature
            if selected_comp_type == "Stage":
                low_temp = st.sidebar.number_input("Low Temperature (°K)", key="LowTemp", value=25.0, format="%.1f")
                high_temp = st.sidebar.number_input("High Temperature (°K)", key="HighTemp", value=270.0, format="%.1f")
            
            # Dictionary to hold component properties
            component_properties = {}
            component_properties["Cold Stage"] = selected_stage_name

            if selected_comp_type == "Standard":
                # Add input fields for Standard component properties
                component_properties["Type"] = "Standard"
                default_upper_stage = st.sidebar.checkbox("Use default upper stage", value=True)
                if not default_upper_stage:
                    component_properties["Warm Stage"] = st.sidebar.selectbox("Warm Stage", [st.session_state.main_stage.name] + [stage.name for stage in st.session_state.main_stage.stages])
                else:
                    component_properties["Warm Stage"] = selected_stage_name
                component_properties["Material"] = st.sidebar.selectbox("Material", mat_list)
                has_interpolation, valid_range, interp_func = find_interpolation(component_properties["Material"]) # Searches for interpolation file, returns True if it exists
                if has_interpolation: # If interpolation file exists
                    component_properties["Interpolate"] = st.sidebar.checkbox(f"Use Interpolation in range :\n{valid_range[0]} K - {valid_range[1]} K", value=True) # Provide checkbox to use interpolation
                if not component_properties["Interpolate"]: # If interpolation is not selected, search for available fits
                    component_properties["Fit Choice"] = st.sidebar.selectbox("Fit Choice", get_material_fit_names(component_properties["Material"]))
                else:
                    component_properties["Fit Choice"] = None
                component_properties["OD (m)"] = st.sidebar.number_input("OD (m)", value=0.0, format="%.3f")
                component_properties["ID (m)"] = st.sidebar.number_input("ID (m)", value=0.0, format="%.3f")
                component_properties["Length (m)"] = st.sidebar.number_input("Length (m)", value=0.0, format="%.3f")
                component_properties["Number"] = st.sidebar.number_input("Number", value=1, format="%d")

            if selected_comp_type == "A/L":
                # Add input fields for A/L component properties
                component_properties["Type"] = "A/L"
                default_upper_stage = st.sidebar.checkbox("Use default upper stage", value=True)
                if not default_upper_stage:
                    component_properties["Warm Stage"] = st.sidebar.selectbox("Warm Stage", [st.session_state.main_stage.name] + [stage.name for stage in st.session_state.main_stage.stages])
                else:
                    component_properties["Warm Stage"] = selected_stage_name
                component_properties["Material"] = st.sidebar.selectbox("Material", mat_list)
                has_interpolation, valid_range , interp_func = find_interpolation(component_properties["Material"]) # Searches for interpolation file, returns True if it exists
                if has_interpolation: # If interpolation file exists
                    component_properties["Interpolate"] = st.sidebar.checkbox(f"Use Interpolation in range :\n{valid_range[0]} K - {valid_range[1]} K", value=True) # Provide checkbox to use interpolation
                if not component_properties["Interpolate"]: # If interpolation is not selected, search for available fits
                    component_properties["Fit Choice"] = st.sidebar.selectbox("Fit Choice", get_material_fit_names(component_properties["Material"]))
                else:
                    component_properties["Fit Choice"] = None
                component_properties["A/L (m)"] = st.sidebar.number_input("A/L (m)", value=0.0, format="%.3f")
                # component_properties["Length (m)"] = st.sidebar.number_input("Length (m)", value=0.0, format="%.3f")
                component_properties["Number"] = st.sidebar.number_input("Number", value=1, format="%d")

            if selected_comp_type == "Coax":
                # Add input fields for Coax component properties
                component_properties["Type"] = "Coax"
                default_upper_stage = st.sidebar.checkbox("Use default upper stage", value=True)
                if not default_upper_stage:
                    component_properties["Warm Stage"] = st.sidebar.selectbox("Warm Stage", [st.session_state.main_stage.name] + [stage.name for stage in st.session_state.main_stage.stages])
                else:
                    component_properties["Warm Stage"] = selected_stage_name
                component_properties["Casing Material"] = st.sidebar.selectbox("Casing Material", mat_list)
                has_interpolation, valid_range , interp_func = find_interpolation(component_properties["Casing Material"]) # Searches for interpolation file, returns True if it exists
                if has_interpolation: # If interpolation file exists
                    component_properties["Casing Interpolate"] = st.sidebar.checkbox(f"Use Interpolation for Casing material in range :\n{valid_range[0]} K - {valid_range[1]} K", value=True) # Provide checkbox to use interpolation
                else:
                    component_properties["Casing Interpolate"] = False
                if not component_properties["Casing Interpolate"]: # If interpolation is not selected, search for available fits
                    component_properties["Casing Fit Choice"] = st.sidebar.selectbox("Fit Choice", get_material_fit_names(component_properties["Casing Material"]))
                else:
                    component_properties["Casing Fit Choice"] = None

                component_properties["Insulator Material"] = st.sidebar.selectbox("Insulator Material", mat_list)
                has_interpolation, valid_range , interp_func = find_interpolation(component_properties["Insulator Material"]) # Searches for interpolation file, returns True if it exists
                if has_interpolation: # If interpolation file exists
                    component_properties["Insulator Interpolate"] = st.sidebar.checkbox(f"Use Interpolation for Insulator material in range :\n{valid_range[0]} K - {valid_range[1]} K", value=True) # Provide checkbox to use interpolation
                else:
                    component_properties["Insulator Interpolate"] = False
                if not component_properties["Insulator Interpolate"]: # If interpolation is not selected, search for available fits
                    component_properties["Insulator Fit Choice"] = st.sidebar.selectbox("Fit Choice", get_material_fit_names(component_properties["Insulator Material"]))
                else:
                    component_properties["Insulator Fit Choice"] = None

                component_properties["Core Material"] = st.sidebar.selectbox("Core Material", mat_list)
                has_interpolation, valid_range, interp_func = find_interpolation(component_properties["Core Material"]) # Searches for interpolation file, returns True if it exists
                if has_interpolation: # If interpolation file exists
                    component_properties["Core Interpolate"] = st.sidebar.checkbox(f"Use Interpolation for Core material in range :\n{valid_range[0]} K - {valid_range[1]} K", value=True) # Provide checkbox to use interpolation
                else:
                    component_properties["Core Interpolate"] = False
                if not component_properties["Core Interpolate"]: # If interpolation is not selected, search for available fits
                    component_properties["Core Fit Choice"] = st.sidebar.selectbox("Fit Choice", get_material_fit_names(component_properties["Core Material"]))
                else:
                    component_properties["Core Fit Choice"] = None


                component_properties["Case OD (m)"] = st.sidebar.number_input("Case OD (m)", value=0.0, format="%.3f")
                component_properties["Insulator OD (m)"] = st.sidebar.number_input("Insulator OD (m)", value=0.0, format="%.3f")
                component_properties["Core OD (m)"] = st.sidebar.number_input("Core OD (m)", value=0.0, format="%.3f")
                component_properties["Length (m)"] = st.sidebar.number_input("Length (m)", value=0.0, format="%.3f")
                component_properties["Number"] = st.sidebar.number_input("Number", value=1, format="%d")

            if selected_comp_type == "Power per Part":
                # Add input fields for Power per Part component properties
                component_properties["Type"] = "Power per Part"
                default_upper_stage = st.sidebar.checkbox("Use default upper stage", value=True)
                # if not default_upper_stage:
                #     component_properties["Warm Stage"] = st.sidebar.selectbox("Warm Stage", [st.session_state.main_stage.name] + [stage.name for stage in st.session_state.main_stage.stages])
                
                component_properties["Power per Part (W)"] = st.sidebar.number_input("Power per Part (W)", value=0.0, format="%.3f")
                component_properties["Number"] = st.sidebar.number_input("Number", value=1, format="%d")

            if "Transient" in selected_stage_name:
                component_properties["Time On (h/d)"] = st.sidebar.number_input("Time On (h/d)", value=0.0, format="%.1f", max_value=24.0, step = 0.5)
                component_properties["Time Off (h/d)"] = st.sidebar.number_input("Time Off (h/d)", value=0.0, format="%.1f", max_value=24.0, step = 0.5)

            if selected_comp_type != "Stage":
                if "4K" in selected_stage_name:
                    component_properties["Providing Vapor"] = st.sidebar.checkbox("Providing Vapor", value=True)
                else:
                    component_properties["Providing Vapor"] = st.sidebar.checkbox("Providing Vapor", value=False)
        ############################################################
        ############################################################


        # Button to add a new component or stage
        if st.sidebar.button("Add", key='add_comp_button') and name:
            if selected_comp_type == "Stage":
                # Add a new stage
                if st.session_state.stages_exist == False:
                    st.session_state.main_stage = Stage(name, high_temp=high_temp, low_temp=low_temp, color=get_color())
                    st.sidebar.success(f"First stage added!")
                    st.session_state.stages_exist = True               
                else:
                    new_stage = Stage(name, high_temp = high_temp, low_temp = low_temp, color=get_color())
                    st.session_state.main_stage.add_stage(new_stage)
                    st.sidebar.success(f"Stage '{name}' added!")
            else:
                # Add a new component to the selected stage
                # selected_stage = next((stage for stage in [st.session_state.main_stage] + st.session_state.main_stage.stages if stage.name == selected_stage_name), None)
                selected_stage = select_stage(selected_stage_name, [st.session_state.main_stage, st.session_state.main_stage.stages])
                upper_stage_name = component_properties.get("Warm Stage", selected_stage_name)
                if upper_stage_name is None:
                    upper_stage_name = selected_stage_name
                else:
                    upper_stage = next((stage for stage in [st.session_state.main_stage] + st.session_state.main_stage.stages if stage.name == upper_stage_name), None)
                if selected_stage:
                    if selected_comp_type == "Standard":
                        selected_stage_temps = {}
                        selected_stage_temps["lowT"] = selected_stage.low_temp
                        if upper_stage_name != selected_stage_name:
                            selected_stage_temps["highT"] = upper_stage.low_temp
                        else:
                            selected_stage_temps["highT"] = selected_stage.high_temp
                        component_properties["Power per Part (W)"] = calculate_power_function(component_properties, selected_stage_temps, A_L = False)
                    new_component = Component(name, properties=component_properties)
                    # list the names of the components currently in the stage
                    component_names = [comp.name for comp in selected_stage.components]
                    if name in component_names:
                        # log the warning
                        log_to_file(f"WARNING: Component '{name}' already exists in Stage '{selected_stage_name}'. Please choose a different name.")
                        st.warning(f"Component '{name}' already exists in '{selected_stage_name}'. Please choose a different name.")
                    else:
                        selected_stage.add_component(new_component)
                    
                    st.sidebar.success(f"Component '{name}' added to '{selected_stage_name}'!")
            st.rerun() 
    
    sidebar_inputs()

    try:
        substages = [sub_stage for sub_stage in st.session_state.main_stage.stages if sub_stage.name != st.session_state.main_stage.name]
        all_stages = [st.session_state.main_stage] + substages
    except AttributeError:
        log_to_file("No stages available. Please add a stage to begin.")
        st.warning("No stages available. Please add a stage to begin.")
        substages = []
        all_stages = []

    # Function to save stages and components to a JSON file
    def save_to_json(stages):
        comps_dict = {
            stage.name : {
                comp.name : comp.properties for comp in stage.components
            } for stage in stages
        }
        stages_dict = {
            stage_ind.name : {
                "lowT" : stage_ind.low_temp,
                "highT" : stage_ind.high_temp,
            } for stage_ind in stages
        }
        power_dict = {
            stage.name : stage.power for stage in stages
        }

        save_dict = {
            "components": comps_dict,
            "stage_details": stages_dict,
            "total_power": power_dict
        }
        return save_dict

    # Button to download JSON
    download_file = st.sidebar.download_button(
            label="Download JSON",
            data=json.dumps(save_to_json(all_stages), indent=4),
            file_name="stages_components.json",
            mime="application/json",
            key="downloadjson"
        )


    # Function to load stages and components from a JSON file
    def load_from_json(json_data):
        stages = []
        for stage_name, stage_details in json_data["stage_details"].items():
            stage = Stage(
                stage_name,
                high_temp=stage_details["highT"],
                low_temp=stage_details["lowT"],
                color=get_color()
            )
            if stage_name in json_data["components"]:
                for comp_name, comp_properties in json_data["components"][stage_name].items():
                    component = Component(comp_name, properties=comp_properties)
                    stage.add_component(component)
            stage.power = json_data["total_power"].get(stage_name, 0)
            stages.append(stage)
        return stages

    # Button to load default JSON
    
    load_example = st.sidebar.button("Load Example Model", key="example_model")
    if load_example:
        # No model has been loaded or started - load the default model
        default_file = f"{file_path}{os.sep}templates{os.sep}BFLD400.json"
        with open(default_file, "r") as f:
            json_data = json.load(f)
        # json_data = json.load(default_file)
        loaded_stages = load_from_json(json_data)
        st.session_state.main_stage = loaded_stages[0]
        st.session_state.main_stage.stages = loaded_stages[1:]
        st.sidebar.success("Default model loaded successfully!")
        st.rerun()

    # Button to upload JSON
    uploaded_file = st.sidebar.file_uploader("Upload JSON", type="json")
    if uploaded_file and st.sidebar.button("Click to load JSON"):
        json_data = json.load(uploaded_file)
        loaded_stages = load_from_json(json_data)
        st.session_state.main_stage = loaded_stages[0]
        st.session_state.main_stage.stages = loaded_stages[1:]
        st.sidebar.success("JSON loaded successfully!")


    clear_button = st.sidebar.button("Clear All", type="primary")
    # with st.sidebar.popover("Clear All"):
    #     name_afterClear = st.sidebar.text_input("Name", key="name_afterClear", value="Stage 1")
    @st.dialog("Clear All Components")
    def clear_all_box():
        st.markdown("Are you sure you want to clear all components and stages? This action cannot be undone.")
        name_afterClear = st.text_input("Name", key="name_afterClear", value="Stage 1")
        low_temp = st.number_input("Low Temperature (°K)", key="LowTemp_afterClear", value=25.0, format="%.1f")
        high_temp = st.number_input("High Temperature (°K)", key="HighTemp_afterClear", value=270.0, format="%.1f")

        st.session_state.main_stage = Stage(name_afterClear, high_temp=high_temp, low_temp=low_temp, color=get_color())
        if st.button("Submit"):
            st.rerun()
    
    if clear_button:
        clear_all_box()
        # st.session_state.main_stage = Stage(name_afterClear, color=get_color())
        st.sidebar.success("All components and stages cleared!")

    ############################################################
    ############################################################

    # Display Functions

    # Function to display a stage with components
    def display_stage(stage):
        safe_name = stage.name.replace(' ', '_').replace('-', '_').replace('.', '_')

        with st.container(key=f"{stage.name}_container"):

            if stage.name not in st.session_state.editing_stage_properties:
                st.session_state.editing_stage_properties[stage.name] = False
            with st.expander(f"{stage.name}", expanded=False):
                # Display stage properties as editable fields
                stage_df = pd.DataFrame([
                                        ["High Temp", f"{stage.high_temp:.2f}"],
                                        ["Low Temp", f"{stage.low_temp:.2f}"], 
                                        ["Power", f"{stage.power:.2e}"]], 
                                        columns=["Property", "Value"])
                stage_df = arrow_safe(stage_df)
                # st.markdown(stage_df.to_html(index=False), unsafe_allow_html=True)
                st.dataframe(stage_df, width='stretch', hide_index=True, on_select="rerun")

                rows = max(np.ceil(len(stage.components)/3).astype(int), 1)
                j = 0
                # Defines number of rows
                for n in range(rows):
                    # For each row, create 3 columns
                    cols = st.columns(min(len(stage.components) + 1,3), border=True)
                    for i in range(len(cols)): #for component in stage.components:
                        with cols[i]:
                            if j > len(stage.components) - 1:
                                break
                            component = stage.components[j]
                            # st.html(f"<div class='banner' style='--stage-color: {stage.color}'>")
                            # st.markdown(f"<div class='component'>", unsafe_allow_html=True)
                            st.markdown(f"<div class='component-name'>{component.name}</div>", unsafe_allow_html=True)

                            # Display component properties as editable fields
                            if st.button(f"Edit {component.name}", key=f"edit_{stage.name}_{component.name}"):
                                st.session_state.editing_component = component
                                st.session_state.editing_stage = stage

                            if st.session_state.get("editing_component") == component:
                                for prop, value in component.properties.items():
                                    if isinstance(value, (float, int)):
                                        new_value = st.number_input(prop, value=float(value) if isinstance(value, float) else int(value))
                                    elif isinstance(value, bool):
                                        new_value = st.checkbox(prop, value=value)
                                    else:
                                        new_value = st.text_input(prop, value)
                                    component.properties[prop] = new_value
                                if st.button("Save Changes", key=f"save_{stage.name}_{component.name}"):
                                    st.session_state.editing_component = None
                                    st.session_state.editing_stage = None
                                    st.success(f"Changes saved for {component.name}!")

                            # Display component properties as a table within the component box
                            if component.properties:
                                df = pd.DataFrame(
                                    [
                                        {
                                            "Property": key,
                                            "Value": (
                                                f"{value:.3e}" if isinstance(value, (float)) and not isinstance(value, (int, bool))
                                                else f"{value:d}" if isinstance(value, int) and not isinstance(value, bool)
                                                else ("True" if value is True else "False") if isinstance(value, bool)
                                                else value
                                            )
                                        }
                                        for key, value in component.properties.items()
                                    ]
                                )
                                # if interpolate is true, then remove Fit choice from dataframe
                                if component.properties.get("Interpolate", False):
                                    df = df[df["Property"] != "Fit Choice"]
                                df = df[df["Property"] != "Cold Stage"]
                                df = arrow_safe(df)
                                st.dataframe(df, width='stretch', hide_index=True)
                            st.markdown("</div>", unsafe_allow_html=True)

                        st.markdown("</div>", unsafe_allow_html=True)
                        j += 1
    # Define Stages

    def get_stage_details(all_stages):
            
        stage_details = {}
        for stage_ind in all_stages:
            stage_details[stage_ind.name] = {"lowT": float(stage_ind.low_temp), "highT": float(stage_ind.high_temp)}

        # Create a dictionary of dictionaries with stage names as keys and component dictionaries as values
        stage_components_dict = {
            stage.name: {
                component.name: component.properties for component in stage.components
            }
            for stage in all_stages
        }
        return stage_components_dict, stage_details
    
    stage_components_dict, stage_details = get_stage_details(all_stages)

    def calc_power_button_press(stage_components_dict, stage_details):
        components_dict = get_all_powers(stage_components_dict, stage_details)
        for stage_name, components in components_dict.items():
            total_power = 0
            for component_name, properties in components.items():
                if "Power per Part (W)" in properties and "Number" in properties:
                    properties["Power Total (W)"] = float(properties["Power per Part (W)"]) * int(properties["Number"])
                    total_power += properties["Power Total (W)"]
            for stage in all_stages:
                if stage.name == stage_name:
                    stage.power = total_power
                    break
        if any(stage.name == "4K - LHe" for stage in all_stages):
            sum_var, updated_cooling_data = get_sum_variance(save_to_json(all_stages))
            # updated_cooling_data = {"NAME" : [0,0]}
        else:
            updated_cooling_data = {"NAME" : [0,0]}
            st.warning("Sum variance is only meant to be calculated with a complete liquid cryogen system. Please add a 4K - LHe stage.")
        return all_stages, updated_cooling_data
    # Function buttons
    button_col1, button_col2 = st.columns(2)
    
    
    button_col1.button("Calculate Power", width="stretch", key="calc_power_button")
    if button_col1:
        all_stages, updated_cooling_data = calc_power_button_press(stage_components_dict, stage_details)

    optim_clicked = st.session_state.get("optimize_clicked", False)
    button_clicked = button_col2.button("Optimize", width="stretch", key="optimize_button")
    optim_number = button_col2.slider("Optimize Points", min_value=5, max_value=100, value=10, step=5, key="optimize_slider")
    if button_clicked:
        st.session_state.optimize_clicked = True
    if button_col2 and st.session_state.optimize_clicked:
        if any(stage.name == "VCS 2" for stage in all_stages) and any(stage.name == "VCS 1" for stage in all_stages) and any(stage.name == "4K - LHe" for stage in all_stages):
            updated_details, optimize_output_data, heatmap = optimize_tm(stage_components_dict, stage_details, num_points = optim_number)
            # get_sum_variance(save_to_json(all_stages))
            # updated_stage_details = stage_details
            # updated_details = stage_components_dict
            # Update the stages and components with the optimized details
            for stage_name, components in updated_details.items():
                for stage in all_stages:
                    if stage.name == stage_name:
                        stage.power = 0  # Reset total power
                        for component_name, properties in components.items():
                            for component in stage.components:
                                if component.name == component_name:
                                    component.properties.update(properties)
                                    if "Power Total (W)" in properties:
                                        stage.power += properties["Power Total (W)"]

                # Update stage temperature details
            for stage_name, details in optimize_output_data["stage_details"].items():
                for stage in all_stages:
                    if stage.name == stage_name:
                        stage.low_temp = details["lowT"]
                        stage.high_temp = details["highT"]
            st.session_state.optimized = heatmap
        else:
            st.warning("Optimization can only run with a complete system. Please add a VCS 2 stage.")
        st.session_state.optimize_clicked = False

    # Display the main stage and nested stages
    st.header("Stages")
    # display_stage(st.session_state.main_stage)
    for sub_stage in all_stages:
        display_stage(sub_stage)

# Second Page Content

updated_temperature_data = [
        {"Stage": stages.name,
        # "High Temperature (K)": f"{stages.high_temp:.2f}", 
        "Stage Temperature (K)": f"{stages.low_temp:.2f}",
        "Total Power (W)": f"{stages.power:.2e}"
        }
        for stages in all_stages
    ]

temp_data_df = pd.DataFrame.from_records(updated_temperature_data) #, columns=["Property", "Value"])
cooling_data_df = pd.DataFrame.from_dict(updated_cooling_data, orient='index', columns=["Value", "Units"])
with tabs[1]:
    temp_data_df = arrow_safe(temp_data_df)
    st.dataframe(temp_data_df, width="stretch", hide_index=True)
    cooling_data_df = arrow_safe(cooling_data_df)
    st.dataframe(cooling_data_df, width="stretch")
with tabs[2]:
    st.header("Allocation")
    st.markdown("Enter the power allocation for each stage or component to determine if the system meets the requirements.")
    for stage in all_stages:
        allocation_dictionary = {}
        st.markdown(f"### {stage.name} - Total Power: {stage.power:.2e} W")
        stage_allocation_value = st.number_input(f"Power Allocation for {stage.name} (W)", value=0.0, format="%.2e", key=f"allocation_{stage.name}")
        allocation_dictionary[f"{stage.name}_total"] = [stage.power, stage_allocation_value]

        for component in stage.components:
            # st.markdown(f"{component.name}")
            allocation_value = st.number_input(f"Power Allocation for {component.name} (W)", value=0.0, format="%.2e", key=f"allocation_{stage.name}_{component.name}")
            allocation_dictionary[f"{stage.name}_{component.name}"] = [component.properties["Power Total (W)"], allocation_value]
        allocation_fig, allocation_ax = allocation_plot(allocation_dictionary)
        left_col, mid_col, right_col = st.columns([0.2, 0.6, 0.2])
        mid_col.pyplot(allocation_fig, width='stretch')
    
with tabs[3]:
    st.header("Plots")

    if st.session_state.stages_exist:
        # Select a stage for plotting
        stage = st.pills("Select Stage for Plot", all_stages, default=all_stages[0], format_func=lambda stage: stage.name, key="selected_stage_plot")

        if stage.components:
            st.subheader(f"Power Distribution for {stage.name}")

            plot_pie_chart(stage)

            # Dropdown to select a component for detailed view
            selected_component = st.selectbox(
                "Select Component for Details",
                stage.components,
                format_func=lambda component: component.name,
                key="selected_component_dropdown"
            )

            # Display selected component details
            if selected_component:
                st.subheader(f"Details for {selected_component.name}")

                component_df = pd.DataFrame(
                    [
                        {
                            "Property": key,
                            "Value": (
                                f"{value:.3e}" if isinstance(value, (int, float)) and not isinstance(value, bool)
                                else ("True" if value is True else "False") if isinstance(value, bool)
                                else value
                            )
                        }
                        for key, value in selected_component.properties.items()
                    ]
                )
                component_df = arrow_safe(component_df)
                st.dataframe(component_df, width="stretch", hide_index=True)

                try:
                    int_fig, int_ax = plot_integral(selected_component, [st.session_state.main_stage, st.session_state.main_stage.stages])
                    left_col, mid_col, right_col = st.columns([0.2, 0.6, 0.2])
                    mid_col.pyplot(int_fig, width="stretch")
                    st.warning(f"If plot does not update to reflect the chosen component, simply reselect the component from the dropdown above to reload the plot.")

                except:
                    st.warning("Integral plot not available for this component type.")
        # Sum Var plot
        left_col, mid_col, right_col = st.columns([0.2, 0.6, 0.2])
        try:
            fig, ax = plt.subplots()

            cmap = plt.cm.jet  # define the colormap
            # extract all colors from the .jet map
            cmaplist = [cmap(i) for i in range(cmap.N)]
            # force the first color entry to be grey

            # create the new map
            cmap = mpl.colors.LinearSegmentedColormap.from_list(
                'Custom cmap', cmaplist, cmap.N)

            # define the bins and normalize
            bounds = np.linspace(-10, 1, 20)
            norm = mpl.colors.BoundaryNorm(bounds, cmap.N)


            [VCS2grid, VCS1grid, SumVarArr] = st.session_state.optimized
            hm = ax.imshow(np.log(SumVarArr), extent=(VCS1grid.min(), VCS1grid.max(), VCS2grid.min(), VCS2grid.max()), origin='lower', cmap="Blues_r", aspect='auto')

            fig.colorbar(hm, label='ln(Sum Variance)')#, cmap=cmap, norm=norm, spacing="proportional", ticks=bounds, boundaries=bounds)#, ticks=np.round(np.linspace(SumVarArr.min(), SumVarArr.max(), 5)), format='%.2f')
            ax.set_ylabel('VCS2 temperature')
            ax.set_xlabel('VCS1 temperature')
            ax.set_title('2D Heatmap of Stage Temperature Variance')
            plt.savefig(f"{file_path}{os.sep}Screenshots{os.sep}heatmap.png", dpi=600, bbox_inches='tight')
            mid_col.pyplot(fig, width="stretch")
        except Exception as e:
            # log_to_file(f"Error {e} : Optimization must be run to display the heatmap. Please click the 'Optimize' button on the main page.")
            st.warning(f"Error {e} Optimization must be run to display the heatmap. Please click the 'Optimize' button on the main page.")

with tabs[5]:
    tab1_content = read_markdown_file(os.path.join(file_path, "about.md"))
    st.markdown(tab1_content, unsafe_allow_html=True)


with tabs[4]:
    st.header("Fit Explorer")
    st.markdown("""
        This section allows you to explore the available fits for each material in the library.
        Select a material from the dropdown to view its available fits and their properties.
    """)
    selected_material = st.selectbox("Select Material", mat_list, key="fit_explorer_material")
    if selected_material:
        has_interpolation, valid_range, interp_func = find_interpolation(selected_material)
        if has_interpolation:
            st.success(f"Interpolation available for {selected_material} in the range {valid_range[0]} K - {valid_range[1]} K.")
        else:
            st.warning(f"No interpolation available for {selected_material}.")
        fit_names = get_material_fit_names(selected_material)
        material_object = get_material(selected_material)
        left_col, mid_col, right_col = st.columns([0.1, 0.8, 0.1])
        if material_object.data_classes is not None and len(material_object.data_classes) != 0:
            toggle_data_plot = st.checkbox(f"Toggle Data",  key=f"checkbox_dataplot")
            if toggle_data_plot:
                allfit_fig, allfit_ax = material_object.plot_all_fits(data=True)
                allfit_ax.legend(bbox_to_anchor=(1.05, 0.5), loc='center left') # Place the legend outside the plot on the right, and left justified
                mid_col.pyplot(allfit_fig, width="stretch")
            else:
                allfit_fig, allfit_ax = material_object.plot_all_fits()
                allfit_ax.legend(bbox_to_anchor=(1.05, 0.5), loc='center left') # Place the legend outside the plot on the right, and left justified
                mid_col.pyplot(allfit_fig, width="stretch")
        else:
            allfit_fig, allfit_ax = material_object.plot_all_fits()
            allfit_ax.legend(bbox_to_anchor=(1.05, 0.5), loc='center left') # Place the legend outside the plot on the right, and left justified
            mid_col.pyplot(allfit_fig, width="stretch")
        if fit_names:
            st.subheader(f"Available Fits for {selected_material}")
            for fit_name in fit_names:
                include_fit = st.checkbox(f"**{fit_name}**", key=f"checkbox_{fit_name}")
                fit_object = get_fit_by_name(selected_material, fit_name)
                if include_fit:
                    st.session_state.fits_to_show.append(fit_object)
                fit_properties = {
                    "Fit Type": fit_object.fit_type,
                    "Temperature Range (K)": f"{fit_object.range[0]} K - {fit_object.range[1]} K",
                    "Reference": "NA"
                }
                has_reference = getattr(fit_object, "reference", None)
                if has_reference is not None:
                    fit_properties["Reference"] = fit_object.reference
                
                fit_df = pd.DataFrame.from_dict(fit_properties, orient='index', columns=["Value"])
                fit_df = arrow_safe(fit_df)
                st.dataframe(fit_df, width="stretch", hide_index=False)

        else:
            st.warning(f"No fits available for {selected_material}.")

    st.header("Compare Fits")
    st.markdown("Use this tool to compare fits across different materials. After selecting a material from the dropdown above, use the checkboxes to the left of each fit name to add it to the following plot. The selected fits will be plotted together for easy comparison.")
    fig, axs = plt.subplots()
    st.session_state.fits_to_show = list(set(st.session_state.fits_to_show)) # Remove duplicates

    plotting_fits = []

    # Generate a list of colors the length of the number of fits to show, using the matplotlib set 1 colormap

    num_unique_fits = 0
    color_dict = {}
    for i, fit in enumerate(st.session_state.fits_to_show): 
        if fit.name not in plotting_fits:
            plotting_fits.append(fit.name)
            palette = mpl.colormaps["Dark2"]
            color_dict[fit.name] = palette(num_unique_fits)
            fit.plot(color=color_dict[fit.name], label=fit.name)
            num_unique_fits += 1
            if num_unique_fits >= 4:  # if too many lines and labels, place legend outside of plot
                axs.legend(bbox_to_anchor=(1.05, 0.5), loc='center left') # Place the legend outside the plot on the right, and left justified
            else:
                axs.legend(loc='best')
    axs.set_title("Selected Fits")
    left_col, mid_col, right_col = st.columns([0.1, 0.8, 0.1])
    mid_col.pyplot(fig, width="stretch")

    clear_button_state = st.button("Clear Selected Fits", key="clear_fits_button")
    if clear_button_state:
        st.session_state.fits_to_show = []
        clear_button_state = False
    
with tabs[6]:
    st.header("Logs")
    st.markdown("This section displays the logs generated during the execution of the application. It can be useful for debugging and tracking the application's behavior.")
    try:
        with open(log_file_path, 'r') as log_file:
            log_contents = log_file.read()
            st.text_area("Log Contents", value=log_contents, height=400)
    except FileNotFoundError:
        st.warning("Log file not found. No logs to display.")

# stop_tracking()
