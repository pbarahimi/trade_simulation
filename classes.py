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
        return f"Trade(Outcome: {result}, Risk: ${self.risk_amount:,.2f}, P&L: ${self.pnl:,.2f})"

class TradingExperiment:
    def __init__(self, num_trades, initial_balance, win_rate, reward_to_risk_ratio, risk_sheet=None):
        self.num_trades = num_trades
        self.initial_balance = initial_balance
        self.current_balance = initial_balance
        self.win_rate = win_rate
        self.reward_to_risk_ratio = reward_to_risk_ratio
        self.loss_limit = 0.94*initial_balance
        self.loss_limit_history = [self.loss_limit]
        self.risk_sheet = risk_sheet

        self.risk_df = self.get_risk_df()
        self.trades = []
        self.equity_curve = [initial_balance]
        self.loss_limit_breached = False
        self.total_pnl = 0
        self.max_drawdown = 0
        self.dd_peak_idx = 0
        self.dd_trough_idx = 0

    def get_risk_df(self) -> pd.DataFrame:
        SHEET_ID = "1HJ9h7UEtUQCXNA58UkZyPsHogJWBAcB1lNWt9nOPMR4"
        # Specify the tab name (optional, defaults to the first sheet)
        SHEET_NAME = self.risk_sheet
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

    def calculate_trade_risk(self) -> float:
        current_profit = self.current_balance - self.initial_balance
        out = self.risk_df.loc[self.risk_df['Total Profit Req to Move to the Next Level']>= current_profit, 'Risk per Trade ($)'].min()
        return float(0.04*current_profit if np.isnan(out) else out)
        
    def run_simulation(self):
        
        for _ in range(self.num_trades):
            outcome = 1 if random.random() < self.win_rate else 0
            risk_amount = self.calculate_trade_risk()
            trade = Trade(outcome, risk_amount, self.reward_to_risk_ratio)
            self.trades.append(trade)
            self.current_balance += trade.pnl
            self.equity_curve.append(self.current_balance)
            
            # Update loss limit logic
            self.loss_limit = min(self.initial_balance, max(self.loss_limit, 0.94 * self.current_balance))
            self.loss_limit_history.append(self.loss_limit) # Track the updated limit
            if not self.loss_limit_breached:
                self.loss_limit_breached = self.current_balance < self.loss_limit
        
        self.total_pnl = self.current_balance - self.initial_balance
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

        # NEW: Loss Limit Line
        fig.add_trace(
            go.Scatter(
                x=list(range(len(self.loss_limit_history))),
                y=self.loss_limit_history,
                mode='lines',
                name='Loss Limit',
                line=dict(color='orange', width=2, dash='dot')
            ),
            secondary_y=False,
        )
        
        # Max Drawdown Stretch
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
                x=list(range(1, len(self.equity_curve))), 
                y=trade_pnls,
                name='Trade P&L',
                marker_color='rgba(150, 150, 150, 0.4)'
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


def report_simulation_stats(exp_lst, prnt=False) -> pd.DataFrame:
    """
    Calculates and reports descriptive statistics for a list of trading simulations.

    This function aggregates key performance metrics (Total P&L, Max P&L, 
    Loss Limit Breaches, and Maximum Drawdown) from a collection of 
    TradingExperiment objects. It calculates the mean, standard deviation, 
    minimum, maximum, and the 5th and 95th percentiles for each metric.

    Args:
        exp_lst (list): A list of TradingExperiment objects resulting from simulations.
        prnt (bool, optional): If True, prints the resulting DataFrame to the console. 
            Defaults to True.

    Returns:
        pandas.DataFrame: A DataFrame where the index consists of the metric names 
            and the columns contain the calculated statistical values 
            (Average, Std Dev, Min, Max, 5th %, 95th %).
    """
    import statistics
    import pandas as pd
    
    total_pnl = []
    max_pnl = []
    breaches = []
    max_DD = []
    
    for exp in exp_lst:
        total_pnl.append(exp.total_pnl)
        max_pnl.append(max(exp.equity_curve))
        breaches.append(1 if getattr(exp, 'loss_limit_breached', False) else 0)
        max_DD.append(exp.max_drawdown)
    
    metrics_data = {
        "Total P&L": total_pnl,
        "Max P&L": max_pnl,
        "Breaches": breaches,
        "Max Drawdown": max_DD
    }
    
    # This dictionary will hold our final calculated rows
    results_summary = {}
    
    for name, data in metrics_data.items():
        if len(data) >= 2:
            perc = statistics.quantiles(data, n=20)
            p5 = perc[0]
            p95 = perc[18]
            std = statistics.stdev(data)
            median = perc[10]
        else:
            p5 = p95 = median = data[0] if data else 0
            std = 0
            
        results_summary[name] = {
            "Average": statistics.mean(data),
            "Median": median,
            "Std Dev": std,
            "Min": min(data),
            "Max": max(data),
            "5th %": p5,
            "95th %": p95
        }
    
    # Convert the summary dictionary into a DataFrame
    # We transpose it (.T) so that the metrics (Total P&L, etc.) are the rows
    df_results = pd.DataFrame(results_summary).T
    
    # Optional: Rename the index for clarity
    df_results.index.name = "Metric"
    
    if prnt:
        print(df_results)
        
    return df_results


class IctRiskExperiment(TradingExperiment):
    """
    A version of the TradingExperiment that uses a constant dollar amount 
    for risk instead of referencing a risk sheet.
    """
    def __init__(self, num_trades, initial_balance, win_rate, reward_to_risk_ratio, risk_levels=[0.04, 0.02, 0.01]):
        # Initialize the parent class
        super().__init__(num_trades, initial_balance, win_rate, reward_to_risk_ratio)
        self.risk_levels = risk_levels
        self.curr_risk_level = self.calculate_trade_risk_level()
        
    def calculate_trade_risk_level(self):
        if not self.trades:
            return self.risk_levels[0]
        # if last trade was a loss, decrease risk otherwise increase risk
        if self.trades[-1].outcome==0:
            return self.risk_levels[min(self.risk_levels.index(self.curr_risk_level)+1, len(self.risk_levels)-1)]
        else:
            return self.risk_levels[max(self.risk_levels.index(self.curr_risk_level)-1, 0)]

    
    def calculate_trade_risk(self) -> float:
        """
        Overrides the parent method to return a constant risk amount.
        """
        # _t = self.curr_risk_level
        self.curr_risk_level = self.calculate_trade_risk_level()
        # if self.trades:
        #     print(f'Last Trade: {self.trades[-1].outcome} || Prior risk level: %{_t*100} || New risk level: %{self.curr_risk_level*100}')
        # else:
        #     print(f'Last Trade: NA || Prior risk level: %{_t*100} || New risk level: %{self.curr_risk_level*100}')
        return self.curr_risk_level * (self.current_balance - self.loss_limit)

def plot_distribution_with_percentiles(data, title="Value Distribution", col='#26b0c9'):
    """
    Plots a histogram of the provided data and adds vertical lines 
    representing the 5th and 95th percentiles.
    """
    import plotly.graph_objects as go
    import numpy as np
    
    # Calculate percentiles using numpy
    p5 = np.percentile(data, 5)
    p95 = np.percentile(data, 95)
    median = np.median(data)
    
    fig = go.Figure()

    # Add the histogram
    fig.add_trace(go.Histogram(
        x=data, 
        name='Frequency', 
        marker_color=col, 
        nbinsx=50,
        opacity=0.75
    ))

    # Add vertical line for 5th percentile
    fig.add_vline(
        x=p5, 
        line_width=2, 
        line_dash="dash", 
        line_color="red", 
        annotation_text=f"5th%: {p5:.2f}", 
        annotation_position="top left"
    )

    # Add vertical line for 95th percentile
    fig.add_vline(
        x=p95, 
        line_width=2, 
        line_dash="dash", 
        line_color="red", 
        annotation_text=f"95th%: {p95:.2f}", 
        annotation_position="top right"
    )

    # Add vertical line for Median
    fig.add_vline(
        x=median, 
        line_width=3, 
        line_color="green", 
        annotation_text=f"Median: {median:.2f}", 
        annotation_position="top"
    )
    
    fig.update_layout(
        title=title,
        xaxis_title="Value",
        yaxis_title="Count",
        template="plotly_white",
        bargap=0.05
    )

    fig.show()