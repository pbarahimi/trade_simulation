import random
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from urllib.parse import quote
import pandas as pd
import numpy as np
import re

class Trade:
    def __init__(self, outcome, risk_amount, reward_to_risk_ratio):
        self.risk_amount = risk_amount
        self.outcome = outcome 
        if self.outcome == 1:
            self.pnl = self.risk_amount * reward_to_risk_ratio
        else:
            self.pnl = -self.risk_amount

    def __str__(self):
        result = "Win" if self.outcome == 1 else "Loss"
        return f"Trade(Outcome: {result}, Risk: ${self.risk_amount}, P&L: ${self.pnl})"

class TradingExperiment:
    def __init__(self, num_trades, initial_balance, win_rate, reward_to_risk_ratio):
        self.num_trades = num_trades
        self.initial_balance = initial_balance
        self.win_rate = win_rate
        self.reward_to_risk_ratio = reward_to_risk_ratio
        self.loss_limit = 0.94*initial_balance

        self.risk_sheet = self.get_risk_sheet()
        self.trades = []
        self.equity_curve = [initial_balance]
        self.loss_limit_breached = False
        self.total_pnl = 0
        self.max_drawdown = 0
        self.dd_peak_idx = 0
        self.dd_trough_idx = 0

    def get_risk_sheet(self) -> pd.DataFrame:
        SHEET_ID = "1HJ9h7UEtUQCXNA58UkZyPsHogJWBAcB1lNWt9nOPMR4"
        # Specify the tab name (optional, defaults to the first sheet)
        SHEET_NAME = "Risk_Mgmt_II"
        sql_query = "SELECT E, H"  # Query to only pull 'Account', 'Pnl', 'Close Time' columns for open trades
        encoded_query = quote(sql_query)
        url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&sheet={SHEET_NAME}&tq={encoded_query}"
        # Load into DataFrame read directly from the url
        df = pd.read_csv(url).fillna("0")
        for c in df.columns:
            df[c] = df[c].apply(
                lambda x: float(re.sub(r"\$", "", re.sub(r"\(", "-", re.sub(r"[,\)]", "", str(x)))))
            )
        return df

    def calculate_trade_risk(self, current_profit) -> float:
        out = self.risk_sheet.loc[self.risk_sheet['Total Profit Req to Move to the Next Level']>= current_profit, 'Risk per Trade ($)'].min()
        return float(0.04*current_profit if np.isnan(out) else out)
        
    def run_simulation(self):
        current_balance = self.initial_balance
        for _ in range(self.num_trades):
            outcome = 1 if random.random() < self.win_rate else 0
            risk_amount = self.calculate_trade_risk(current_balance-self.initial_balance)
            trade = Trade(outcome, risk_amount, self.reward_to_risk_ratio)
            # print(trade)
            self.trades.append(trade)
            current_balance += trade.pnl
            self.equity_curve.append(current_balance)
            self.loss_limit = max(self.initial_balance, max(self.loss_limit, 0.94*current_balance))
            self.loss_limit_breached = current_balance < self.loss_limit
        
        self.total_pnl = current_balance - self.initial_balance
        self._calculate_max_drawdown()

    def _calculate_max_drawdown(self):
        peak = self.equity_curve[0]
        peak_idx = 0
        max_dd = 0
        
        for i, value in enumerate(self.equity_curve):
            if value > peak:
                peak = value
                peak_idx = i
            
            drawdown = peak - value
            if drawdown > max_dd:
                max_dd = drawdown
                self.dd_peak_idx = peak_idx
                self.dd_trough_idx = i
        
        self.max_drawdown = max_dd

    def plot_equity_curve(self):
        # Create figure with secondary y-axis
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        
        # 1. Primary Y-Axis: Equity Curve
        fig.add_trace(
            go.Scatter(
                x=list(range(len(self.equity_curve))), 
                y=self.equity_curve, 
                mode='lines', 
                name='Account Balance',
                line=dict(color='blue')
            ),
            secondary_y=False,
        )
        
        # Highlight Max Drawdown Stretch
        fig.add_trace(
            go.Scatter(
                x=[self.dd_peak_idx, self.dd_trough_idx],
                y=[self.equity_curve[self.dd_peak_idx], self.equity_curve[self.dd_trough_idx]],
                mode='lines+markers',
                name='Max DD Stretch',
                line=dict(color='red', width=3, dash='dash'),
                marker=dict(color='red', size=8)
            ),
            secondary_y=False,
        )
        
        # 2. Secondary Y-Axis: Individual Trade P&L
        trade_pnls = [t.pnl for t in self.trades]
        fig.add_trace(
            go.Bar(
                x=list(range(1, len(self.equity_curve))), # Shifted by 1 to align with trade index
                y=trade_pnls,
                name='Trade P&L',
                marker_color='rgba(150, 150, 150, 0.4)' # Light grey for better visibility
            ),
            secondary_y=True,
        )
        
        fig.update_layout(
            title=f"Trading Strategy Simulation ({self.num_trades} Trades)",
            xaxis_title="Trade Number",
            template="plotly_white",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        
        fig.update_yaxes(title_text="<b>Account Balance ($)</b>", secondary_y=False)
        fig.update_yaxes(title_text="<b>Trade P&L ($)</b>", secondary_y=True)
        
        fig.show()

    def report_results(self):
        print(f"--- Simulation Results ---")
        print(f"Total P&L: ${self.total_pnl:,.2f}")
        print(f"Maximum Drawdown: ${self.max_drawdown:,.2f}")
        print(f"Max DD Peak: Trade {self.dd_peak_idx} | Trough: Trade {self.dd_trough_idx}")
        print(f"Final Balance: ${self.equity_curve[-1]:,.2f}")
        print(f"Loss Limit Breached: {self.loss_limit_breached}")