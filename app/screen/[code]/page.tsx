import GameUI from '@/components/game-ui';
export default async function Page({params}:{params:Promise<{code:string}>}){const {code}=await params;return <GameUI role="screen" code={code}/>;}
