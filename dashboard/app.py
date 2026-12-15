import os
from datetime import date
from decimal import Decimal

import requests
import streamlit as st
import pandas as pd
import plotly.express as px


# --------------------------------------------------
# CONFIGURACIÓN
# --------------------------------------------------

st.set_page_config(
    page_title="Cierre Financiero",
    page_icon="💰",
    layout="wide",
)

GRAPHQL_URL = os.getenv(
    "GRAPHQL_URL",
    "http://api:8000/graphql"
)

st.title("Cierre Financiero")
st.caption("Sistema de consulta y análisis financiero")


# --------------------------------------------------
# CONEXIÓN CON GRAPHQL
# --------------------------------------------------

def graphql_request(query, variables=None, token=None):
    headers = {
        "Content-Type": "application/json"
    }

    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.post(
            GRAPHQL_URL,
            json={
                "query": query,
                "variables": variables or {}
            },
            headers=headers,
            timeout=20,
        )

        response.raise_for_status()
        result = response.json()

        if result.get("errors"):
            messages = [
                error.get("message", "Error GraphQL")
                for error in result["errors"]
            ]
            raise Exception("\n".join(messages))

        return result.get("data", {})

    except requests.RequestException as error:
        raise Exception(
            f"No fue posible conectar con la API: {error}"
        )


# --------------------------------------------------
# INICIO DE SESIÓN
# --------------------------------------------------

def login(email, password):
    query = """
    mutation Login($email: String!, $password: String!) {
        login(email: $email, password: $password) {
            accessToken
            tokenType
            expiresIn
            user {
                id
                name
                email
                role
                companyName
                permissions
            }
        }
    }
    """

    data = graphql_request(
        query,
        {
            "email": email,
            "password": password
        }
    )

    return data["login"]


if "token" not in st.session_state:
    st.session_state.token = None

if "user" not in st.session_state:
    st.session_state.user = None


if not st.session_state.token:

    st.subheader("Iniciar sesión")

    with st.form("login_form"):
        email = st.text_input(
            "Correo electrónico"
        )

        password = st.text_input(
            "Contraseña",
            type="password"
        )

        submitted = st.form_submit_button(
            "Ingresar",
            use_container_width=True
        )

    if submitted:
        try:
            result = login(email, password)

            st.session_state.token = result["accessToken"]
            st.session_state.user = result["user"]

            st.rerun()

        except Exception as error:
            st.error(str(error))

    st.stop()


# --------------------------------------------------
# INFORMACIÓN DEL USUARIO
# --------------------------------------------------

user = st.session_state.user
token = st.session_state.token

header_col1, header_col2 = st.columns([4, 1])

with header_col1:
    st.write(
        f"**Usuario:** {user['name']}  \n"
        f"**Empresa:** {user['companyName']}  \n"
        f"**Rol:** {user['role']}"
    )

with header_col2:
    if st.button("Cerrar sesión"):
        st.session_state.token = None
        st.session_state.user = None
        st.rerun()


# --------------------------------------------------
# CONSULTAR CUENTAS
# --------------------------------------------------

def get_accounts():
    query = """
    query Accounts {
        accounts {
            id
            name
            openingBalance
        }
    }
    """

    data = graphql_request(
        query,
        token=token
    )

    return data["accounts"]


try:
    accounts = get_accounts()

except Exception as error:
    st.error(f"No se pudieron consultar las cuentas: {error}")
    st.stop()


if not accounts:
    st.warning("No hay cuentas activas disponibles.")
    st.stop()


# --------------------------------------------------
# FILTROS
# --------------------------------------------------

st.divider()
st.subheader("Filtros financieros")

account_options = {
    f"{account['name']} (ID: {account['id']})": account
    for account in accounts
}

col1, col2, col3 = st.columns(3)

with col1:
    selected_account_name = st.selectbox(
        "Cuenta",
        list(account_options.keys())
    )

selected_account = account_options[
    selected_account_name
]

with col2:
    from_date = st.date_input(
        "Fecha inicial",
        value=date(2026, 11, 1),
        key="from_date"
    )

with col3:
    to_date = st.date_input(
        "Fecha final",
        value=date(2026, 11, 7),
        key="to_date"
    )


if from_date > to_date:
    st.error("La fecha inicial no puede ser posterior a la fecha final.")
    st.stop()


# --------------------------------------------------
# CONSULTAR SERIE FINANCIERA
# --------------------------------------------------

def get_financial_series(account_id, start_date, end_date):
    query = """
    query FinancialSeries(
        $accountId: Int!,
        $fromDate: Date!,
        $toDate: Date!
    ) {
        accountFinancialSeries(
            accountId: $accountId,
            fromDate: $fromDate,
            toDate: $toDate
        ) {
            accountId
            accountName
            fromDate
            toDate
            openingBalance
            totalIncome
            totalExpense
            closingBalance
            days {
                day
                income
                expense
                net
                closingBalance
            }
        }
    }
    """

    data = graphql_request(
        query,
        {
            "accountId": account_id,
            "fromDate": start_date.isoformat(),
            "toDate": end_date.isoformat()
        },
        token=token
    )

    return data["accountFinancialSeries"]


try:
    series = get_financial_series(
        selected_account["id"],
        from_date,
        to_date
    )

except Exception as error:
    st.error(f"No se pudo consultar la información financiera: {error}")
    st.stop()


# --------------------------------------------------
# MÉTRICAS FINANCIERAS
# --------------------------------------------------

st.divider()
st.subheader("Resumen financiero")

metric1, metric2, metric3, metric4 = st.columns(4)

metric1.metric(
    "Saldo inicial",
    f"${Decimal(series['openingBalance']):,.2f}"
)

metric2.metric(
    "Ingresos",
    f"${Decimal(series['totalIncome']):,.2f}"
)

metric3.metric(
    "Egresos",
    f"${Decimal(series['totalExpense']):,.2f}"
)

metric4.metric(
    "Saldo final",
    f"${Decimal(series['closingBalance']):,.2f}"
)


# --------------------------------------------------
# PREPARAR DATOS DIARIOS
# --------------------------------------------------

daily_data = []

for day in series["days"]:
    daily_data.append({
        "Fecha": day["day"],
        "Ingresos": float(Decimal(day["income"])),
        "Egresos": float(Decimal(day["expense"])),
        "Movimiento neto": float(Decimal(day["net"])),
        "Saldo final": float(Decimal(day["closingBalance"])),
    })

df = pd.DataFrame(daily_data)


# --------------------------------------------------
# GRÁFICA 1: INGRESOS Y EGRESOS
# --------------------------------------------------

st.divider()
st.subheader("Movimientos diarios")

movement_df = df.melt(
    id_vars=["Fecha"],
    value_vars=["Ingresos", "Egresos"],
    var_name="Tipo",
    value_name="Importe"
)

fig_movements = px.bar(
    movement_df,
    x="Fecha",
    y="Importe",
    color="Tipo",
    barmode="group",
    title="Ingresos y egresos por día",
    labels={
        "Fecha": "Fecha",
        "Importe": "Importe ($)",
        "Tipo": "Movimiento"
    }
)

st.plotly_chart(
    fig_movements,
    use_container_width=True
)


# --------------------------------------------------
# GRÁFICA 2: EVOLUCIÓN DEL SALDO
# --------------------------------------------------

st.subheader("Evolución del saldo")

fig_balance = px.line(
    df,
    x="Fecha",
    y="Saldo final",
    markers=True,
    title="Saldo acumulado diario",
    labels={
        "Fecha": "Fecha",
        "Saldo final": "Saldo ($)"
    }
)

st.plotly_chart(
    fig_balance,
    use_container_width=True
)


# --------------------------------------------------
# TABLA DE MOVIMIENTOS DIARIOS
# --------------------------------------------------

st.divider()
st.subheader("Detalle financiero diario")

st.dataframe(
    df,
    use_container_width=True,
    hide_index=True
)


# --------------------------------------------------
# GRÁFICA 3: SALDO FINAL DE CUENTAS ACTIVAS
# --------------------------------------------------

st.divider()
st.subheader("Comparación de cuentas")

account_balances = []

for account in accounts:
    try:
        account_series = get_financial_series(
            account["id"],
            from_date,
            to_date
        )

        account_balances.append({
            "Cuenta": account["name"],
            "Saldo final": float(
                Decimal(account_series["closingBalance"])
            )
        })

    except Exception as error:
        st.warning(
            f"No se pudo consultar la cuenta {account['name']}: {error}"
        )

if account_balances:
    balances_df = pd.DataFrame(account_balances)

    fig_accounts = px.bar(
        balances_df,
        x="Cuenta",
        y="Saldo final",
        title="Saldo final por cuenta activa",
        labels={
            "Cuenta": "Cuenta",
            "Saldo final": "Saldo ($)"
        },
        text_auto=".2f"
    )

    st.plotly_chart(
        fig_accounts,
        use_container_width=True
    )

else:
    st.warning("No fue posible obtener los saldos de las cuentas.")


# --------------------------------------------------
# PIE DE PÁGINA
# --------------------------------------------------

st.divider()

st.caption(
    "Cierre Financiero | Datos consultados mediante GraphQL"
)