import {describe,expect,it} from 'vitest'
import {correct,decimal,share} from './metrics'

describe('Model Lab',()=>{
  it('counts the diagonal only',()=>expect(correct([[143,0,0],[2,35,1],[2,0,19]])).toBe(197))
  it('normalizes within a real class',()=>expect(share([2,0,19],2)).toBeCloseTo(19/21))
  it('keeps zero support distinct from zero recall',()=>{
    expect(share([0,0,0],0)).toBeNull()
    expect(share([21,0,0],2)).toBe(0)
  })
  it('preserves four decimal places for macro-F1',()=>expect(decimal(.2763)).toBe('0,2763'))
})
