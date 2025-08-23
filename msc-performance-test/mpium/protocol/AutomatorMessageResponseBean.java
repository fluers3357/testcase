package com.meituan.android.testability.automator.bean;

import org.json.JSONObject;

public class AutomatorMessageResponseBean {
    private String id;
    private JSONObject result;

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public JSONObject getResult() {
        return result;
    }

    public void setResult(JSONObject result) {
        this.result = result;
    }
}
