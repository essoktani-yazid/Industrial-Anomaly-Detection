import type {ModelKey} from '../types'

export const networks:ModelKey[]=['resnet18_improved','baseline_cnn']
export const modelNames={resnet18_improved:'ResNet-18',baseline_cnn:'BaselineCNN'}
export const decimal=(value:number)=>value.toFixed(4).replace('.',',')
export const correct=(matrix:number[][])=>matrix.reduce((sum,row,i)=>sum+row[i],0)
export function share(row:number[],col:number){
  const total=row.reduce((sum,n)=>sum+n,0)
  return total ? row[col]/total : null
}
