// Contrôle facultatif dans PostgreSQL embarqué. Exécuter depuis la racine du dépôt.
import { readFileSync } from 'node:fs'
import { strict as assert } from 'node:assert'
import { PGlite } from '@electric-sql/pglite'
const read = f => readFileSync(f, 'utf8')
const db = new PGlite()
function csv(file) {
  const data = read(file).trim()
  // Les deux extraits concernés ne contiennent ni cellule avec virgule ni retour interne.
  assert(!data.includes('"'), 'Le lecteur simple exige un extrait sans cellule CSV délimitée.')
  const [head,...body] = data.split(/\r?\n/).map(row=>row.split(','))
  assert(body.every(row=>row.length===head.length))
  return {head,body}
}
try {
  console.log((await db.query('SELECT version() AS engine')).rows[0].engine)
  await db.exec(read('sql/tables.sql'))
  for (const name of ['retail','web']) {
    const {head,body}=csv('data/'+name+'.csv')
    for(let i=0;i<body.length;i+=1000){
      const batch = body.slice(i,i+1000)
      let n=0
      const values=batch.map(row=>'('+row.map(() => '$'+(++n)).join(',')+')').join(',')
      await db.query('INSERT INTO meridien.'+name+' VALUES '+values,batch.flat())
    }
    assert.equal(head.length, name==='retail'?3:7)
  }
  await db.exec(read('sql/compare.sql'))
  let total=0
  for(const name of ['web','retail']){
    const {head,body}=csv('dax/'+name+'.csv')
    const fields = head.slice(2)
    const expected = new Map(body.map(([p,s,...v])=>[p+'|'+s,v]))
    assert.equal(expected.size,body.length)
    const rows = (await db.query(read('sql/check_'+name+'.sql'))).rows
    for (const row of rows) {
      const key=row.period_key+'|'+row.segment_key
      assert(expected.has(key),key)
      const ref=expected.get(key)
      fields.forEach((f,i)=>{
        const id=key+' '+f
        if(ref[i]==='') assert.equal(row[f],null,id)
        else {
          assert.notEqual(row[f],null,id)
          const tol = f==='orders'?0:1e-8
          const original = ref[i].startsWith("'-") ? ref[i].slice(1) : ref[i]
          assert(Math.abs(Number(row[f])-Number(original))<=tol,id)
        }
        total++
      })
      expected.delete(key)
    }
    assert.equal(expected.size,0)
    console.log(name,rows.length,'périmètres vérifiés')
  }
  console.log(total,'comparaisons PostgreSQL et exports DAX, aucune divergence')
} finally { await db.close() }
