import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import statsmodels.api as sm
from statsmodels.stats.diagnostic import het_breuschpagan, het_white
import os

# ========================================
# CONFIGURACIÓN DE LA PÁGINA
# ========================================
st.set_page_config(page_title="Dashboard de Morosidad", layout="wide")
st.title("Dashboard de Morosidad: Relación con Inflación, Tasas de Interés y Desempleo")

# ========================================
# CARGA Y PREPROCESAMIENTO DE DATOS (con caché)
# ========================================
@st.cache_data
def cargar_datos():
    # Buscar el archivo Excel en el mismo directorio que este script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    ruta_excel = os.path.join(script_dir, "Base_Historica_Comercial.xlsx")
    
    # Si no existe, intentar con ruta absoluta antigua (por compatibilidad)
    if not os.path.exists(ruta_excel):
        ruta_excel = "C:/Users/marti/Desktop/ARCHIVOS DE PAU/Base_Historica_Comercial.xlsx"
    
    if not os.path.exists(ruta_excel):
        st.error(f"❌ No se encontró el archivo Excel en:\n- {os.path.join(script_dir, 'Base_Historica_Comercial.xlsx')}\n- {ruta_excel}\n\nPor favor, coloca el archivo en la misma carpeta que este script o corrige la ruta.")
        return [pd.DataFrame() for _ in range(6)]
    
    try:
        datos = pd.read_excel(ruta_excel)
    except Exception as e:
        st.error(f"Error al leer el archivo Excel: {e}")
        return [pd.DataFrame() for _ in range(6)]
    
    # Verificar columnas necesarias
    columnas_requeridas = ['año', 'mes', 'saldo', 'saldo_etapa1_mas_etapa2', 'clave_estado']
    columnas_faltantes = [col for col in columnas_requeridas if col not in datos.columns]
    if columnas_faltantes:
        st.error(f"❌ Faltan columnas en el Excel: {columnas_faltantes}\nColumnas encontradas: {list(datos.columns)}")
        return [pd.DataFrame() for _ in range(6)]
    
    # Renombrar columnas macro (si existen, si no, crear con valores por defecto)
    renombrar = {
        'TASA DE INTERES': 'Tasa_interes_mensual',
        'INFLACION MENSUAL': 'Inflacion_mensual',
        'TASA DE DESEMPLEO': 'Tasa_desempleo'
    }
    for old, new in renombrar.items():
        if old in datos.columns:
            datos.rename(columns={old: new}, inplace=True)
        else:
            st.warning(f"⚠️ No se encontró la columna '{old}'. Se creará con valores 0.")
            datos[new] = 0
    
    # Crear columna fecha
    datos['fecha'] = pd.to_datetime(dict(year=datos['año'], month=datos['mes'], day=1))
    
    # Morosidad mensual total (nacional)
    morosidad_mensual_total = datos.groupby('fecha').agg(
        total_saldo=('saldo', 'sum'),
        total_saldo_sano=('saldo_etapa1_mas_etapa2', 'sum')
    ).reset_index()
    morosidad_mensual_total['Indice_morosidad'] = np.where(
        morosidad_mensual_total['total_saldo'] != 0,
        (morosidad_mensual_total['total_saldo'] - morosidad_mensual_total['total_saldo_sano']) / morosidad_mensual_total['total_saldo'] * 100,
        0
    )
    
    # Series macro mensuales (nacional)
    inflacion_mensual = datos[['año', 'mes', 'Inflacion_mensual']].drop_duplicates().sort_values(['año', 'mes'])
    inflacion_mensual['fecha'] = pd.to_datetime(dict(year=inflacion_mensual['año'], month=inflacion_mensual['mes'], day=1))
    
    interes_mensual = datos[['año', 'mes', 'Tasa_interes_mensual']].drop_duplicates().sort_values(['año', 'mes'])
    interes_mensual['fecha'] = pd.to_datetime(dict(year=interes_mensual['año'], month=interes_mensual['mes'], day=1))
    
    desempleo_mensual = datos[['año', 'mes', 'Tasa_desempleo']].drop_duplicates().sort_values(['año', 'mes'])
    desempleo_mensual['fecha'] = pd.to_datetime(dict(year=desempleo_mensual['año'], month=desempleo_mensual['mes'], day=1))
    
    # Morosidad por estado
    morosidad_por_estado = datos.groupby(['fecha', 'clave_estado']).agg(
        total_saldo=('saldo', 'sum'),
        total_saldo_sano=('saldo_etapa1_mas_etapa2', 'sum')
    ).reset_index()
    morosidad_por_estado['Indice_morosidad'] = np.where(
        morosidad_por_estado['total_saldo'] != 0,
        (morosidad_por_estado['total_saldo'] - morosidad_por_estado['total_saldo_sano']) / morosidad_por_estado['total_saldo'] * 100,
        0
    )
    
    # Variables macro por estado
    inflacion_por_estado = datos[['año', 'mes', 'Inflacion_mensual', 'clave_estado']].drop_duplicates()
    inflacion_por_estado['fecha'] = pd.to_datetime(dict(year=inflacion_por_estado['año'], month=inflacion_por_estado['mes'], day=1))
    
    interes_por_estado = datos[['año', 'mes', 'Tasa_interes_mensual', 'clave_estado']].drop_duplicates()
    interes_por_estado['fecha'] = pd.to_datetime(dict(year=interes_por_estado['año'], month=interes_por_estado['mes'], day=1))
    
    desempleo_por_estado = datos[['año', 'mes', 'Tasa_desempleo', 'clave_estado']].drop_duplicates()
    desempleo_por_estado['fecha'] = pd.to_datetime(dict(year=desempleo_por_estado['año'], month=desempleo_por_estado['mes'], day=1))
    
    # Panel completo
    PANEL_COMPLETO = morosidad_por_estado.merge(
        inflacion_por_estado[['fecha', 'clave_estado', 'Inflacion_mensual']], on=['fecha', 'clave_estado']
    ).merge(
        interes_por_estado[['fecha', 'clave_estado', 'Tasa_interes_mensual']], on=['fecha', 'clave_estado']
    ).merge(
        desempleo_por_estado[['fecha', 'clave_estado', 'Tasa_desempleo']], on=['fecha', 'clave_estado']
    )
    
    # Ranking último año
    ultimo_año = PANEL_COMPLETO['fecha'].max() - pd.DateOffset(months=12)
    ranking_ultimo_año = (
        PANEL_COMPLETO[PANEL_COMPLETO['fecha'] >= ultimo_año]
        .groupby('clave_estado')['Indice_morosidad']
        .mean()
        .reset_index()
        .rename(columns={'Indice_morosidad': 'promedio_morosidad'})
        .sort_values('promedio_morosidad', ascending=False)
    )
    
    return (morosidad_mensual_total, inflacion_mensual, interes_mensual, desempleo_mensual,
            PANEL_COMPLETO, ranking_ultimo_año)

# Cargar datos
(morosidad_mensual_total, inflacion_mensual, interes_mensual, desempleo_mensual,
 PANEL_COMPLETO, ranking_ultimo_año) = cargar_datos()

# Si los datos están vacíos, detener ejecución
if morosidad_mensual_total.empty:
    st.stop()

# ========================================
# FILTROS LATERALES
# ========================================
st.sidebar.header("Filtros interactivos")

# Rango de fechas
fecha_min = PANEL_COMPLETO['fecha'].min()
fecha_max = PANEL_COMPLETO['fecha'].max()
fecha_rango = st.sidebar.date_input(
    "Rango de fechas",
    value=(fecha_min, fecha_max),
    min_value=fecha_min,
    max_value=fecha_max
)
if len(fecha_rango) == 2:
    start_date, end_date = pd.to_datetime(fecha_rango[0]), pd.to_datetime(fecha_rango[1])
else:
    start_date, end_date = fecha_min, fecha_max

# Selección de estados
estados_choices = sorted(PANEL_COMPLETO['clave_estado'].unique())
estados_seleccionados = st.sidebar.multiselect(
    "Seleccionar estado(s):",
    options=estados_choices,
    default=estados_choices
)

# Variable X para regresiones
variable_x = st.sidebar.selectbox(
    "Variable independiente (X):",
    options=['Inflacion_mensual', 'Tasa_interes_mensual', 'Tasa_desempleo'],
    format_func=lambda x: {'Inflacion_mensual': 'Inflación mensual',
                           'Tasa_interes_mensual': 'Tasa de Interés',
                           'Tasa_desempleo': 'Tasa de Desempleo'}[x]
)

# Mostrar línea de regresión
incluir_regresion = st.sidebar.checkbox("Mostrar línea de regresión en scatter", value=True)

# Variable para facet_wrap
facet_var = st.sidebar.selectbox(
    "Variable para facet_wrap:",
    options=['Inflacion_mensual', 'Tasa_interes_mensual', 'Tasa_desempleo'],
    format_func=lambda x: {'Inflacion_mensual': 'Inflación',
                           'Tasa_interes_mensual': 'Tasa de Interés',
                           'Tasa_desempleo': 'Tasa de Desempleo'}[x]
)

st.sidebar.markdown("---")
st.sidebar.info("Dashboard interactivo para explorar la relación entre morosidad y variables macroeconómicas por estado.")

# ========================================
# FUNCIÓN AUXILIAR PARA FILTRAR POR FECHA
# ========================================
def filter_by_date(df, start, end):
    return df[(df['fecha'] >= start) & (df['fecha'] <= end)]

# ========================================
# TABS PRINCIPALES
# ========================================
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📈 Series Temporales",
    "🔍 Relaciones Bivariadas",
    "🌍 Comparación por Estado (Facets)",
    "🗺️ Mapa de Calor y Ranking",
    "📅 Eventos 2020 y 2021"
])

# ----- TAB 1: Series Temporales -----
with tab1:
    col1, col2 = st.columns(2)
    df_moro_filt = filter_by_date(morosidad_mensual_total, start_date, end_date)
    if not df_moro_filt.empty:
        fig_moro = px.line(df_moro_filt, x='fecha', y='Indice_morosidad', title='Serie de Morosidad (%)')
        fig_moro.update_traces(line=dict(color='purple'))
        col1.plotly_chart(fig_moro, use_container_width=True)
    else:
        col1.warning("Sin datos en este rango")

    df_inf_filt = filter_by_date(inflacion_mensual, start_date, end_date)
    if not df_inf_filt.empty:
        fig_inf = px.line(df_inf_filt, x='fecha', y='Inflacion_mensual', title='Inflación Mensual Anualizada')
        fig_inf.update_traces(line=dict(color='red'))
        col2.plotly_chart(fig_inf, use_container_width=True)
    else:
        col2.warning("Sin datos en este rango")

    col3, col4 = st.columns(2)
    df_int_filt = filter_by_date(interes_mensual, start_date, end_date)
    if not df_int_filt.empty:
        fig_int = px.line(df_int_filt, x='fecha', y='Tasa_interes_mensual', title='Tasa de Interés Mensual')
        fig_int.update_traces(line=dict(color='purple'))
        col3.plotly_chart(fig_int, use_container_width=True)
    else:
        col3.warning("Sin datos en este rango")

    df_des_filt = filter_by_date(desempleo_mensual, start_date, end_date)
    if not df_des_filt.empty:
        fig_des = px.line(df_des_filt, x='fecha', y='Tasa_desempleo', title='Tasa de Desempleo Mensual')
        fig_des.update_traces(line=dict(color='#8B6508'))
        col4.plotly_chart(fig_des, use_container_width=True)
    else:
        col4.warning("Sin datos en este rango")

# ----- TAB 2: Relaciones Bivariadas (MODIFICADO: sin intercepto para Interés y Desempleo) -----
with tab2:
    df_panel_filt = PANEL_COMPLETO[
        (PANEL_COMPLETO['fecha'] >= start_date) &
        (PANEL_COMPLETO['fecha'] <= end_date) &
        (PANEL_COMPLETO['clave_estado'].isin(estados_seleccionados))
    ]
    if df_panel_filt.empty:
        st.warning("No hay datos con los filtros seleccionados.")
    else:
        # Scatter plot
        fig_scatter = px.scatter(df_panel_filt, x=variable_x, y='Indice_morosidad', color='clave_estado',
                                 title=f'Relación entre Índice de Morosidad y {variable_x}',
                                 labels={'Indice_morosidad': 'Índice de Morosidad', variable_x: variable_x})
        if incluir_regresion:
            if len(df_panel_filt) >= 2:
                # Determinar si la variable requiere regresión sin intercepto
                sin_intercepto = variable_x in ['Tasa_interes_mensual', 'Tasa_desempleo']
                x_vals = df_panel_filt[variable_x].values
                y_vals = df_panel_filt['Indice_morosidad'].values
                if sin_intercepto:
                    # Regresión lineal sin intercepto: y = b*x -> b = sum(x*y)/sum(x^2)
                    b = np.sum(x_vals * y_vals) / np.sum(x_vals**2)
                    x_range = np.linspace(x_vals.min(), x_vals.max(), 100)
                    y_line = b * x_range
                    fig_scatter.add_trace(go.Scatter(x=x_range, y=y_line, mode='lines',
                                                     name='Regresión lineal (sin intercepto)', line=dict(color='black')))
                else:
                    # Regresión con intercepto
                    z = np.polyfit(x_vals, y_vals, 1)
                    p = np.poly1d(z)
                    x_range = np.linspace(x_vals.min(), x_vals.max(), 100)
                    fig_scatter.add_trace(go.Scatter(x=x_range, y=p(x_range), mode='lines',
                                                     name='Regresión lineal', line=dict(color='black')))
            else:
                st.info("No hay suficientes puntos para mostrar la línea de regresión.")
        st.plotly_chart(fig_scatter, use_container_width=True)

        # Regresión OLS y pruebas de homocedasticidad
        sin_intercepto = variable_x in ['Tasa_interes_mensual', 'Tasa_desempleo']
        if sin_intercepto:
            X = df_panel_filt[variable_x].values.reshape(-1, 1)  # sin constante
            model = sm.OLS(df_panel_filt['Indice_morosidad'], X).fit()
        else:
            X = sm.add_constant(df_panel_filt[variable_x])
            model = sm.OLS(df_panel_filt['Indice_morosidad'], X).fit()
        
        reg_summary = model.summary().as_text()
        st.subheader("Resultados de regresión lineal")
        st.text(reg_summary)

        # Pruebas de homocedasticidad
        try:
            bp_test = het_breuschpagan(model.resid, model.model.exog)
            white_test = het_white(model.resid, model.model.exog)
            robust_se = model.get_robustcov_results(cov_type='HC1')
            if sin_intercepto:
                hetero_text = f"""
                **Breusch-Pagan test:** LM = {bp_test[0]:.4f}, p-value = {bp_test[1]:.4f}
                **White test:** LM = {white_test[0]:.4f}, p-value = {white_test[1]:.4f}

                **Coeficientes con errores robustos (HC1):**
                Pendiente ({variable_x}): {robust_se.params[0]:.4f} (se={robust_se.bse[0]:.4f})
                """
            else:
                hetero_text = f"""
                **Breusch-Pagan test:** LM = {bp_test[0]:.4f}, p-value = {bp_test[1]:.4f}
                **White test:** LM = {white_test[0]:.4f}, p-value = {white_test[1]:.4f}

                **Coeficientes con errores robustos (HC1):**
                Constante: {robust_se.params[0]:.4f} (se={robust_se.bse[0]:.4f})
                {variable_x}: {robust_se.params[1]:.4f} (se={robust_se.bse[1]:.4f})
                """
        except Exception as e:
            hetero_text = f"Error en pruebas de homocedasticidad: {e}"
        st.subheader("Pruebas de homocedasticidad")
        st.markdown(hetero_text)

# ----- TAB 3: Comparación por Estado (Facets) -----
with tab3:
    df_facet = PANEL_COMPLETO[
        (PANEL_COMPLETO['fecha'] >= start_date) &
        (PANEL_COMPLETO['fecha'] <= end_date) &
        (PANEL_COMPLETO['clave_estado'].isin(estados_seleccionados))
    ]
    if df_facet.empty:
        st.warning("No hay datos con los filtros seleccionados.")
    else:
        # Nota: El trendline de Plotly siempre incluye intercepto.
        # Para mantener la coherencia con tu análisis, se deja así.
        fig_facet = px.scatter(
            df_facet,
            x=facet_var,
            y='Indice_morosidad',
            facet_col='clave_estado',
            trendline='ols',
            trendline_color_override='blue',
            title=f'Relación por estado: Índice de Morosidad vs {facet_var}',
            labels={'Indice_morosidad': 'Índice de Morosidad'}
        )
        fig_facet.update_traces(selector=dict(mode='lines'), line=dict(dash='solid', width=1.5))
        st.plotly_chart(fig_facet, use_container_width=True)

# ----- TAB 4: Mapa de Calor y Ranking -----
with tab4:
    # Heatmap
    df_heat = PANEL_COMPLETO.copy()
    df_heat['año'] = df_heat['fecha'].dt.year
    heat_data = df_heat.groupby(['clave_estado', 'año'])['Indice_morosidad'].mean().reset_index()
    pivot = heat_data.pivot(index='clave_estado', columns='año', values='Indice_morosidad')
    if not pivot.empty:
        zmid = np.nanmean(pivot.values) if not np.all(np.isnan(pivot.values)) else None
        fig_heat = go.Figure(data=go.Heatmap(z=pivot.values, x=pivot.columns, y=pivot.index,
                                             colorscale='Reds', zmid=zmid,
                                             hovertemplate='Estado: %{y}<br>Año: %{x}<br>Morosidad: %{z:.2f}%'))
        fig_heat.update_layout(title='Mapa de calor: Morosidad por estado y año',
                               xaxis_title='Año', yaxis_title='Estado')
        st.plotly_chart(fig_heat, use_container_width=True)
    else:
        st.warning("No hay datos suficientes para el mapa de calor.")

    # Ranking de últimos 12 meses
    df_rank = ranking_ultimo_año[ranking_ultimo_año['clave_estado'].isin(estados_seleccionados)]
    if not df_rank.empty:
        fig_rank = px.bar(df_rank, x='promedio_morosidad', y='clave_estado', orientation='h',
                          title='Ranking de Morosidad Promedio (últimos 12 meses)',
                          labels={'promedio_morosidad': 'Morosidad promedio (%)', 'clave_estado': 'Estado'})
        fig_rank.update_layout(yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig_rank, use_container_width=True)
        st.subheader("Tabla de ranking")
        st.dataframe(df_rank, use_container_width=True)
    else:
        st.warning("No hay datos para el ranking en los estados seleccionados.")

# ----- TAB 5: Eventos 2020 y 2021 -----
with tab5:
    df_eventos = filter_by_date(morosidad_mensual_total, start_date, end_date)
    if not df_eventos.empty:
        df_2020 = df_eventos.copy()
        df_2020['periodo'] = np.where(df_2020['fecha'] < pd.to_datetime('2020-03-01'), 'Pre-2020', 'Post-2020')
        fig2020 = px.line(df_2020, x='fecha', y='Indice_morosidad', color='periodo',
                          title='Morosidad: Pre vs Post inicio de pandemia (marzo 2020)')
        st.plotly_chart(fig2020, use_container_width=True)

        df_2021 = df_eventos.copy()
        df_2021['periodo'] = np.where(df_2021['fecha'] < pd.to_datetime('2021-01-01'), 'Pre-2021', 'Post-2021')
        fig2021 = px.line(df_2021, x='fecha', y='Indice_morosidad', color='periodo',
                          title='Morosidad: Pre vs Post 2021')
        st.plotly_chart(fig2021, use_container_width=True)
    else:
        st.warning("No hay datos en el rango de fechas seleccionado.")
