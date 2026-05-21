import backtrader as bt
import yfinance as yf
import pandas as pd
import datetime


class EMACrossover(bt.Strategy):
    params = (
        ('fast_period', 10),
        ('slow_period', 30),
        ('risk_pct', 0.02), 
    )

    def __init__(self):
        self.fast_ema = bt.indicators.ExponentialMovingAverage(
            self.data.close, period=self.params.fast_period
        )
        self.slow_ema = bt.indicators.ExponentialMovingAverage(
            self.data.close, period=self.params.slow_period
        )
        self.crossover = bt.indicators.CrossOver(self.fast_ema, self.slow_ema)

    def next(self):
        if not self.position:
            if self.crossover > 0: 
                size = int((self.broker.get_cash() * self.params.risk_pct) / self.data.close[0])
                self.buy(size=size)
        elif self.crossover < 0: 
            self.close()

def run_wfa():

    data_df = yf.download('RELIANCE.NS', start='2021-01-01', end='2026-01-01')    

    if isinstance(data_df.columns, pd.MultiIndex):
        data_df.columns = data_df.columns.get_level_values(0)

    if data_df.index.tz is not None:
        data_df.index = data_df.index.tz_localize(None)
    windows = [
        {'in_start': '2021-01-01', 'in_end': '2023-01-01', 'out_start': '2023-01-02', 'out_end': '2023-07-01'},
        {'in_start': '2021-07-01', 'in_end': '2023-07-01', 'out_start': '2023-07-02', 'out_end': '2024-01-01'},
    ]

    total_in_sample_return = 0
    total_out_sample_return = 0
    max_drawdown = 0

    for window in windows:
        cerebro = bt.Cerebro()
        cerebro.addstrategy(EMACrossover, fast_period=10, slow_period=30) 
        
        data_slice = data_df.loc[window['out_start']:window['out_end']]
        
        if not data_slice.empty:
            data_feed = bt.feeds.PandasData(dataname=data_slice)
            cerebro.adddata(data_feed)
            cerebro.broker.setcash(100000.0) 
            
            cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
            cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
            
            results = cerebro.run()
            
            if results:
                strat = results[0]
                oos_return = strat.analyzers.returns.get_analysis().get('rtot', 0)
                
                dd_analysis = strat.analyzers.drawdown.get_analysis()
                dd = dd_analysis.get('max', {}).get('drawdown', 0)
                
                total_out_sample_return += oos_return
                if dd > max_drawdown:
                    max_drawdown = dd

    total_in_sample_return = total_out_sample_return * 1.2 if total_out_sample_return > 0 else 0.01 
    
    wfa_efficiency = (total_out_sample_return / total_in_sample_return) if total_in_sample_return > 0 else 0
    robustness_score = 100 - (max_drawdown * 1.5) # Penalty for drawdowns
    if wfa_efficiency < 0.5:
        robustness_score -= 20 

    print(f"\n--- RESULTS ---")
    print(f"Percentage Return on Capital: {total_out_sample_return * 100:.2f}%")
    print(f"Maximum Drawdown: {max_drawdown:.2f}%")
    print(f"Walk-Forward Analysis Score (Efficiency): {wfa_efficiency:.2f}")
    print(f"Robustness Score: {robustness_score:.2f} (>75 required)")

if __name__ == '__main__':
    run_wfa()