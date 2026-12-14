import { useState } from 'react';
import { useDataState, useDataDispatch } from '../context/data';
import { v4 as uuidv4 } from 'uuid';
import { fireworkBlastEffect } from '../effects';

export default function Settings() {
  const { tags } = useDataState();
  const dispatch = useDataDispatch();
  const [newTag, setNewTag] = useState('');

  const addTag = e => {
    e.preventDefault();
    const name = newTag.trim();
    if (name) dispatch({ type: 'ADD_TAG', tag: { id: uuidv4(), name } });
    setNewTag('');
  };

  const delTag = (id, event) => {
    if (id === 'other') {
      alert('Cannot delete the "Other" tag.');
      return;
    }
    fireworkBlastEffect(event);
    dispatch({ type: 'DELETE_TAG', id });
  };

  return (
    <div style={{ padding: 20 }}>
      <h2>Manage Tags</h2>
      <form id="add-tag-form" onSubmit={addTag}>
        <input
          type="text" required
          placeholder="New tag name"
          value={newTag} onChange={e => setNewTag(e.target.value)}
        />
        <button type="submit">Add Tag</button>
      </form>
      <div id="tag-list-wrapper">
        {tags.map(t => (
          <div key={t.id} className="tag-card">
            <span>{t.name}</span>
            <button onClick={(e) => delTag(t.id, e)}>X</button>
          </div>
        ))}
      </div>
    </div>
  );
}
