import { useCallback, useMemo, useState } from 'react';
import { useDataState, useDataDispatch } from '../context/data';
import TransactionCard from '../components/TransactionCard';
import DateFilter from '../components/DateFilter';
import { moneyBlast } from '../effects';
import { NO_FILTER, filterByDate, newTransaction } from '../utils';
import emerald from '../images/emerald-Photoroom.png';

export default function Dashboard() {
  const { balance, transactions, tags } = useDataState();
  const dispatch = useDataDispatch();
  const [filter, setFilter] = useState(NO_FILTER);
  const visible = useMemo(() => filterByDate(transactions, filter), [transactions, filter]);

  // Stable callbacks (they only depend on dispatch), so the memoized cards
  // that did not change are not re-rendered on every keystroke.
  const updateTxn = useCallback(txn => dispatch({ type: 'UPDATE_TXN', txn }), [dispatch]);
  const deleteTxn = useCallback((id, event) => {
    moneyBlast(event);
    dispatch({ type: 'DELETE_TXN', id });
  }, [dispatch]);

  return (
    <div id="content-wrapper">
      <div className="balance-display-wrapper">
        <div id="balance-display">{balance.toFixed(2)} <img src={emerald} alt="coin" style={{ width: '3rem', verticalAlign: 'middle' }} /></div>
        <button id="add-transaction-button" onClick={() => dispatch({ type: 'ADD_TXN', txn: newTransaction() })}>+</button>
      </div>

      <DateFilter value={filter} onChange={setFilter} />

      <div id="transaction-list">
        {visible.map(txn => (
          <TransactionCard key={txn.id} txn={txn} tags={tags} onUpdate={updateTxn} onDelete={deleteTxn} />
        ))}
      </div>
    </div>
  );
}
