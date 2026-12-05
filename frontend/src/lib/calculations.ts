export interface SimulatorInputs {
  category: string;
  baselineMonthlySpend: number;
  reductionPercentage: number;
  expectedAnnualReturn: number;
  projectionYears: number;
}

export interface SimulatorProjectionPoint {
  year: number;
  label: string;
  simpleCashSaved: number;
  compoundedWealth: number;
}

export interface SimulatorResults {
  reducedMonthlySpend: number;
  monthlySavings: number;
  annualSavings: number;
  threeYearCompound: number;
  fiveYearCompound: number;
  tenYearCompound: number;
  projections: SimulatorProjectionPoint[];
  equivalentMilestone: string;
}

export function computeSimulatorProjections(inputs: SimulatorInputs): SimulatorResults {
  const reductionFactor = inputs.reductionPercentage / 100.0;
  const monthlySavings = inputs.baselineMonthlySpend * reductionFactor;
  const reducedMonthlySpend = inputs.baselineMonthlySpend - monthlySavings;
  const annualSavings = monthlySavings * 12;

  const monthlyReturn = inputs.expectedAnnualReturn / 100.0 / 12.0;
  const projections: SimulatorProjectionPoint[] = [];

  let compoundedBalance = 0;
  let simpleCash = 0;

  for (let year = 1; year <= Math.max(inputs.projectionYears, 10); year++) {
    for (let m = 1; m <= 12; m++) {
      compoundedBalance = (compoundedBalance + monthlySavings) * (1 + monthlyReturn);
      simpleCash += monthlySavings;
    }

    if (year <= inputs.projectionYears || year === 3 || year === 5 || year === 10) {
      projections.push({
        year,
        label: `Yr ${year}`,
        simpleCashSaved: Math.round(simpleCash),
        compoundedWealth: Math.round(compoundedBalance),
      });
    }
  }

  // Calculate 3, 5, 10 yr balances
  const getBalAtYear = (targetYear: number) => {
    let bal = 0;
    for (let m = 1; m <= targetYear * 12; m++) {
      bal = (bal + monthlySavings) * (1 + monthlyReturn);
    }
    return Math.round(bal);
  };

  const threeYearCompound = getBalAtYear(3);
  const fiveYearCompound = getBalAtYear(5);
  const tenYearCompound = getBalAtYear(10);

  let equivalentMilestone = "";
  if (fiveYearCompound >= 50000) {
    equivalentMilestone = "Funds 50% of a suburban property down payment";
  } else if (fiveYearCompound >= 25000) {
    equivalentMilestone = "Fully covers a luxury 6-month sabbatical";
  } else if (fiveYearCompound >= 10000) {
    equivalentMilestone = "Completely pays for an international expedition";
  } else {
    equivalentMilestone = "Builds a full 3-month living expense buffer";
  }

  return {
    reducedMonthlySpend: Math.round(reducedMonthlySpend),
    monthlySavings: Math.round(monthlySavings),
    annualSavings: Math.round(annualSavings),
    threeYearCompound,
    fiveYearCompound,
    tenYearCompound,
    projections: projections.slice(0, inputs.projectionYears),
    equivalentMilestone,
  };
}
