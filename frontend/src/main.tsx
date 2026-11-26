import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { App } from "./app/app";
import "./styles.css";
import { Providers } from "./app/providers";

const root = document.getElementById("root");
if (!root) throw new Error("Application root is missing");
ReactDOM.createRoot(root).render(<React.StrictMode><Providers><BrowserRouter><App /></BrowserRouter></Providers></React.StrictMode>);
