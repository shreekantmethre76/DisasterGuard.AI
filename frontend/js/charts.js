
// DisasterGuard AI - Weather Charts

const WeatherCharts = {

    chart: null,


    clear() {

        if (this.chart) {

            this.chart.destroy();

            this.chart = null;

        }

    },


    render(days) {

        this.clear();

        if (!window.Chart || !days.length) {
            return;
        }

        const canvas =
            document.getElementById("weather-chart");

        const labels = days.map(day => {

            return new Date(
                `${day.date}T12:00:00+05:30`
            ).toLocaleDateString("en-IN", {

                day: "numeric",

                month: "short",

                timeZone: "Asia/Kolkata"

            });

        });

        this.chart = new Chart(canvas, {

            type: "line",

            data: {

                labels: labels,

                datasets: [

                    {

                        label: "Maximum Temperature (°C)",

                        data: days.map(
                            day => day.max_temperature_c
                        ),

                        borderColor: "#fb923c",

                        backgroundColor: "#fb923c",

                        borderWidth: 2,

                        tension: 0.35,

                        pointRadius: 4,

                        yAxisID: "temperature"

                    },

                    {

                        label: "Minimum Temperature (°C)",

                        data: days.map(
                            day => day.min_temperature_c
                        ),

                        borderColor: "#38bdf8",

                        backgroundColor: "#38bdf8",

                        borderWidth: 2,

                        tension: 0.35,

                        pointRadius: 4,

                        yAxisID: "temperature"

                    },

                    {

                        type: "bar",

                        label: "Rainfall (mm)",

                        data: days.map(
                            day => day.rainfall_mm
                        ),

                        backgroundColor:
                            "rgba(34, 211, 238, 0.25)",

                        borderColor: "#22d3ee",

                        borderWidth: 1,

                        borderRadius: 5,

                        yAxisID: "rainfall"

                    }

                ]

            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                interaction: {

                    mode: "index",

                    intersect: false

                },

                plugins: {

                    legend: {

                        labels: {

                            color: "#94a3b8",

                            usePointStyle: true,

                            padding: 20,

                            font: {
                                size: 11
                            }

                        }

                    },

                    tooltip: {

                        backgroundColor: "#141e30",

                        titleColor: "#f1f5f9",

                        bodyColor: "#cbd5e1",

                        borderColor: "#263449",

                        borderWidth: 1,

                        padding: 12

                    }

                },

                scales: {

                    x: {

                        ticks: {
                            color: "#94a3b8"
                        },

                        grid: {
                            display: false
                        }

                    },

                    temperature: {

                        type: "linear",

                        position: "left",

                        title: {

                            display: true,

                            text: "Temperature (°C)",

                            color: "#94a3b8"

                        },

                        ticks: {
                            color: "#94a3b8"
                        },

                        grid: {
                            color: "#263449"
                        }

                    },

                    rainfall: {

                        type: "linear",

                        position: "right",

                        beginAtZero: true,

                        suggestedMax: 5,

                        title: {

                            display: true,

                            text: "Rainfall (mm)",

                            color: "#94a3b8"

                        },

                        ticks: {
                            color: "#94a3b8"
                        },

                        grid: {
                            drawOnChartArea: false
                        }

                    }

                }

            }

        });

    }

};

// DisasterGuard AI - Disaster Assessment Charts

const AssessmentCharts = {

    chart: null,


    clear() {

        if (this.chart) {

            this.chart.destroy();

            this.chart = null;

        }

        document.getElementById(
            "assessment-chart"
        ).parentElement.hidden = true;

    },


    // Reusable chart generator

    createChart(
        type,
        labels,
        datasets,
        axisTitle
    ) {

        this.clear();

        if (!window.Chart || !labels.length) {
            return;
        }

        const canvas = document.getElementById(
            "assessment-chart"
        );

        canvas.parentElement.hidden = false;

        this.chart = new Chart(canvas, {

            type: type,

            data: {
                labels: labels,
                datasets: datasets
            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                interaction: {
                    mode: "index",
                    intersect: false
                },

                plugins: {

                    legend: {

                        labels: {
                            color: "#94a3b8",
                            usePointStyle: true,
                            padding: 18
                        }

                    },

                    tooltip: {

                        backgroundColor: "#141e30",

                        titleColor: "#f1f5f9",

                        bodyColor: "#cbd5e1",

                        padding: 12

                    }

                },

                scales: {

                    x: {

                        ticks: {
                            color: "#94a3b8"
                        },

                        grid: {
                            display: false
                        }

                    },

                    y: {

                        beginAtZero: true,

                        title: {
                            display: true,
                            text: axisTitle,
                            color: "#94a3b8"
                        },

                        ticks: {
                            color: "#94a3b8"
                        },

                        grid: {
                            color: "#263449"
                        }

                    }

                }

            }

        });

    },


    // Flood river discharge chart

    renderFlood(days) {

        this.createChart(

            "line",

            days.map(day => day.date),

            [

                {

                    label: "River Discharge",

                    data: days.map(
                        day => day.river_discharge_m3s
                    ),

                    borderColor: "#38bdf8",

                    backgroundColor:
                        "rgba(56, 189, 248, 0.12)",

                    borderWidth: 2,

                    fill: true,

                    tension: 0.2,

                    pointRadius: 4

                }

            ],

            "River Discharge (m³/s)"

        );

    },


    // Earthquake magnitude distribution

    renderEarthquake(distribution) {

        this.createChart(

            "bar",

            [
                "Below 4",
                "4 to <5",
                "5 to <6",
                "6 and above"
            ],

            [

                {

                    label: "Recorded Earthquakes",

                    data: [

                        distribution.below_4 ?? null,

                        distribution.four_to_below_5 ?? null,

                        distribution.five_to_below_6 ?? null,

                        distribution.six_and_above ?? null

                    ],

                    backgroundColor: [

                        "#38bdf8",
                        "#fbbf24",
                        "#fb923c",
                        "#f87171"

                    ],

                    borderRadius: 6

                }

            ],

            "Number of Recorded Events"

        );

    },


    // Cyclone local wind outlook

    renderCyclone(days) {

        this.createChart(

            "line",

            days.map(day => day.date),

            [

                {

                    label: "Maximum Wind Speed",

                    data: days.map(
                        day => day.max_wind_speed_kmh
                    ),

                    borderColor: "#38bdf8",

                    backgroundColor: "#38bdf8",

                    borderWidth: 2,

                    tension: 0.2

                },

                {

                    label: "Maximum Wind Gusts",

                    data: days.map(
                        day => day.max_wind_gusts_kmh
                    ),

                    borderColor: "#a78bfa",

                    backgroundColor: "#a78bfa",

                    borderWidth: 2,

                    tension: 0.2

                }

            ],

            "Local Wind Speed (km/h)"

        );

    },


    // Landslide rolling rainfall chart

    renderLandslide(days) {

        this.createChart(

            "line",

            days.map(day => day.assessment_date),

            [

                {

                    label: "Previous 7-Day Rainfall",

                    data: days.map(
                        day => day.rainfall_7d_mm
                    ),

                    borderColor: "#38bdf8",

                    backgroundColor: "#38bdf8",

                    borderWidth: 2,

                    tension: 0.2

                },

                {

                    label: "Previous 15-Day Rainfall",

                    data: days.map(
                        day => day.rainfall_15d_mm
                    ),

                    borderColor: "#fb923c",

                    backgroundColor: "#fb923c",

                    borderWidth: 2,

                    tension: 0.2

                }

            ],

            "Rolling Rainfall (mm)"

        );

    }

};