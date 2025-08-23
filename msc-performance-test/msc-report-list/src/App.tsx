import './App.scss';
import { UseSecondUnitContext } from './context/UnitContext';
import { SelectedRoundContext } from './context/SelectedRoundContext';
import { TestDataContext } from './context/TestDataContext';
import { ParamsContext } from './context/ParamsContext';
import { DetailPanel } from './section/Detail';
import { Header } from './section/Header'
import { Summary } from './section/Summary'
import { Params } from './section/Params'
import { WarningBanner } from './section/WarningBanner'

function App() {
    return (
        <TestDataContext.Provider>
            <SelectedRoundContext.Provider>
                <UseSecondUnitContext.Provider>
                    <ParamsContext.Provider>
                        <div className="App">
                            <Header />
                            <WarningBanner />
                            <Params />
                            <Summary />
                            <DetailPanel />
                        </div>
                    </ParamsContext.Provider>
                </UseSecondUnitContext.Provider>
            </SelectedRoundContext.Provider>
        </TestDataContext.Provider>
    );
}

export default App;
