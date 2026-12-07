import type {Metadata} from 'next';
import './globals.css';
export const metadata:Metadata={title:'Смута · Совет земли',description:'Коллективная историческая игра о Смутном времени.'};
export default function RootLayout({children}:{children:React.ReactNode}){return <html lang="ru"><body>{children}</body></html>;}
