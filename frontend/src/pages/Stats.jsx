import { useMemo, useState } from 'react';
import { Pie } from 'react-chartjs-2';
import { Chart as ChartJS, ArcElement, Tooltip, Legend } from 'chart.js';
import { useDataState } from '../context/data';
import DateFilter from '../components/DateFilter';
import { NO_FILTER, filterByDate } from '../utils';

ChartJS.register(ArcElement, Tooltip, Legend);

export default function Stats() {
  const { transactions, tags } = useDataState();

  const [filter, setFilter] = useState(NO_FILTER);
  const filtered = useMemo(() => filterByDate(transactions, filter), [transactions, filter]);

  // map tag IDs to names
  const tagMap = Object.fromEntries(tags.map(t => [t.id, t.name]));

  // split and group
  const groupByTag = (txs) => {
    const result = {};
    txs.forEach(tx => {
      const name = tagMap[tx.tag] || 'Unknown';
      result[name] = (result[name] || 0) + Math.abs(tx.amount);
    });
    return result;
  };

  const earningsData = (() => {
    const data = groupByTag(filtered.filter(tx => tx.amount > 0));
    return {
      labels: Object.keys(data),
      datasets: [{
        data: Object.values(data),
        backgroundColor: [
          '#3d550c',
          '#81b622',
          '#ecf87f',
          '#59981a',  
          '#a4d05f',
          '#78b44b',
          '#b2eb6e',
          '#72a204',// Mr. Nodirbek, feel free to change colours here. I went with a Creeper-y https://www.canva.com/colors/color-palettes/healthy-leaves/ so far.
        ],
      }],
    };
  })();

  const spendingsData = (() => {
    const data = groupByTag(filtered.filter(tx => tx.amount < 0));
    return {
      labels: Object.keys(data),
      datasets: [{
        data: Object.values(data),
        backgroundColor: [
          '#d94c25',
          '#e8692b',
          '#f68b3e',
          '#f7a645',
          '#f79c2d',
          '#f5742e',
          '#f2462e',
          '#d22a1b',
        ],
      }],
    };
  })();

  return (
    <div style={{ padding: 20 }}>
      <h2>Statistics</h2>

      <DateFilter value={filter} onChange={setFilter} style={{ marginBottom: 20 }} />

      <div className="stats-charts" style={{ display: 'flex', justifyContent: 'space-around' }}>
        <div>
          <h3>Spendings by Tag</h3>
          <Pie data={spendingsData} />
        </div>
        <div>
          <h3>Earnings by Tag</h3>
          <Pie data={earningsData} />
        </div>
      </div>
    </div>
  );
}
